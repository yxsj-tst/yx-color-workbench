"""Lab GPU command/save association over the existing exclusive completion publisher."""
import copy
import hashlib
from pathlib import Path
import command_request_codec as request
from command_result_codec import require,fields
from restore_resource_registry import safe_path
from restore_recovery_service import canonical,strict_json,publish_completion_record
SCHEMA='gpu-command-save-ticket-v0-lab'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def make_ticket(message,*,root,context,writer_pid):
 request.validate(message);require(message['operation']=='submit' and message['action']=='set_scratch' and message['payload']['b']==0,'unsupported lab command')
 require(message['compatibility']==request.COMPATIBILITY and message['input_semantics_hash']==sha(canonical(context)),'lab context mismatch')
 require(type(writer_pid) is int and writer_pid>0,'invalid writer process')
 ticket=dict(schema=SCHEMA,original_request=copy.deepcopy(message),root=str(Path(root).absolute()),context=copy.deepcopy(context),writer_pid=writer_pid)
 return canonical(ticket),sha(canonical(ticket))
class GPUCommandSaveService:
 def __init__(self,ticket_path,*,ticket_pin):self.ticket_path=Path(ticket_path);self.pin=ticket_pin
 def _ticket(self):
  raw=self.ticket_path.read_bytes();require(sha(raw)==self.pin,'ticket changed');t=strict_json(raw)
  fields(t,{'schema','original_request','root','context','writer_pid'});require(t['schema']==SCHEMA,'ticket schema')
  encoded,_=make_ticket(t['original_request'],root=t['root'],context=t['context'],writer_pid=t['writer_pid']);require(encoded==canonical(t),'ticket invalid')
  safe_path(t['root'],self.ticket_path);return t
 def _proof(self,t,observed,*,reader_pid,reader_returncode,reader_prefix):
  require(type(reader_pid) is int and reader_pid!=t['writer_pid'] and type(reader_returncode) is int and reader_returncode==0,'no fresh normal reader')
  for key in ('pid','index','revision','update_calls','width','height','source_flags','filter_flags'):require(type(observed[key]) is int,'invalid native counter')
  m=t['original_request'];identity=m['requested_binding'];context=t['context'];root=Path(t['root']);fingerprint=request.semantic_hash(m)
  require(observed['pid']==reader_pid and observed['loaded'] is True and observed['update_calls']==0 and observed['binding']==identity,'reader scope or writes')
  require(observed['index']==0 and observed['input_hash']==m['input_semantics_hash'] and observed['width']==context['width'] and observed['height']==context['height'],'reader context')
  require(observed['source_flags']==1|(8 if context['custom'] else 0)|(32768 if context['source_srgb'] else 0),'reader source flags')
  require(observed['filter_flags']==1|(32768 if context['filter_srgb'] else 0),'reader filter flags')
  raw=safe_path(root,root/'saved.json').read_bytes();graph=strict_json(raw)
  require(graph['uuid']==identity['obs_source_uuid'] and len(graph.get('filters',[]))==1,'saved source mismatch')
  f=graph['filters'][0];require(f['uuid']==identity['filter_instance_id'] and f['id']=='p4-gpu-identity-filter' and f['enabled'] is True,'saved filter mismatch')
  settings=f['settings'];saved=settings['lab_command'];fields(saved,{'request','request_hash','result_revision'})
  request.validate(saved['request'])
  require(saved['request']==m and saved['request_hash']==fingerprint and observed['saved_command']==saved,'saved command correlation')
  revision=m['expected_revision']+1;gain=m['payload']['a']/100
  require(type(saved['result_revision']) is int and saved['result_revision']==revision and type(settings['lab_revision']) is int and settings['lab_revision']==revision and settings['lab_gain']==gain,'saved result mismatch')
  require(observed['revision']==revision and len(observed['settings'])==1,'live revision')
  state=observed['settings'][0]
  for key in ('revision','settings_revision','updates'):require(type(state[key]) is int,'invalid callback counter')
  require(state['gain']==state['settings_gain']==gain and state['revision']==state['settings_revision']==revision and state['updates']==1,'live state mismatch or replay')
  input_bytes=safe_path(root,root/'a.bin').read_bytes();require(sha(input_bytes)==context['input_sha256'],'input changed')
  before=safe_path(root,root/'save-1-first.bin').read_bytes();require(before==safe_path(root,root/'save-1-repeat.bin').read_bytes(),'saved pixel repeat')
  prefix=safe_path(root,reader_prefix);after=safe_path(root,str(prefix)+'-0-first.bin').read_bytes()
  require(after==safe_path(root,str(prefix)+'-0-repeat.bin').read_bytes() and before==after,'restart pixel mismatch')
  require(len(after)==context['width']*context['height']*(8 if context['format']=='rgba16f' else 4),'pixel shape')
  result_state=dict(schema='gpu-lab-command-state-v0',revision=revision,gain=gain,render_context=context)
  return dict(schema='gpu-command-completion-v0-lab',binding=identity,command_id=m['command_id'],request_hash=fingerprint,result=dict(revision=revision,state_hash=sha(canonical(result_state))),input_semantics_hash=m['input_semantics_hash'],evidence_hashes=dict(graph=sha(raw),input=sha(input_bytes),saved_pixels=sha(before),reloaded_pixels=sha(after)),persistence_scope='process_restart_readback')
 def inspect(self,observed,*,query,reader_pid,reader_returncode,reader_prefix):
  report=dict(schema='gpu-command-save-observation-v0-lab',status='unknown',execution='unknown',result=None,persistence_scope='none',write_gate='blocked',may_replay=False,reason='evidence_missing_or_divergent')
  try:
   request.validate(query);require(query['operation']=='query','query only');t=self._ticket();m=t['original_request']
   require(query['requested_binding']==m['requested_binding'] and query['command_id']==m['command_id'] and query['expected_request_hash']==request.semantic_hash(m),'query correlation')
   proof=self._proof(t,observed,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
   report.update(execution='saved_command_observed',result=proof['result'],reason='completion_missing')
   path=safe_path(t['root'],Path(t['root'])/'completion.json')
   if path.exists():
    if strict_json(path.read_bytes())==proof:report.update(status='save_confirmed_process_restart',persistence_scope='process_restart_readback',reason='completion_verified')
    else:report['reason']='completion_mismatch'
  except (OSError,ValueError,KeyError,TypeError,IndexError,RecursionError):pass
  return report
 def confirm(self,observed,*,query,reader_pid,reader_returncode,reader_prefix,session_can_confirm=False):
  require(type(session_can_confirm) is bool and session_can_confirm,'confirmation not authorized')
  request.validate(query);t=self._ticket();m=t['original_request'];require(query['operation']=='query' and query['requested_binding']==m['requested_binding'] and query['command_id']==m['command_id'] and query['expected_request_hash']==request.semantic_hash(m),'confirmation scope')
  proof=self._proof(t,observed,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
  publish_completion_record(t['root'],safe_path(t['root'],Path(t['root'])/'completion.json'),proof)
  return self.inspect(observed,query=query,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
