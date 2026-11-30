"""C01 proof Adapter for real frontend native receipts; reuses the exclusive publisher."""
import hashlib,json
from pathlib import Path
import command_request_codec as request
from command_result_codec import require
from restore_recovery_service import canonical,strict_json,publish_completion_record
from restore_resource_registry import safe_path
from verify_gpu_settings_chain_evidence import pixel_errors

def sha(raw):return hashlib.sha256(raw).hexdigest()
def state_hash(binding,input_hash,revision,value):return sha(b'native-command-state-v0-lab\n'+canonical(dict(binding=binding,input_semantics_hash=input_hash,result_revision=revision,result_value=value)))
class NativeCommandSaveService:
 def __init__(self,root,*,ticket_pin):self.root=Path(root).resolve();self.ticket_pin=ticket_pin
 def _proof(self,query):
  root=self.root;raw=safe_path(root,root/'ticket.json').read_bytes();require(sha(raw)==self.ticket_pin,'ticket changed');t=strict_json(raw);require(t['schema']=='native-command-save-ticket-v0-lab','ticket schema');m=t['original_request'];request.validate(m);request.validate(query);fingerprint=request.semantic_hash(m);identity=m['requested_binding'];revision=m['expected_revision']+1;value={0:22,25:33,50:11,100:0}[m['payload']['a']]
  require(query['operation']=='query' and query['requested_binding']==identity and query['command_id']==m['command_id'] and query['expected_request_hash']==fingerprint,'query mismatch')
  require(t['writer_pid']!=t['reader_pid'] and t['writer_exit_code']==t['reader_exit_code']==0,'no fresh normal reader')
  for file,h in t['artifacts'].items():require(sha(safe_path(root,root/file).read_bytes())==h,'artifact changed')
  def events(file):
   text=file.read_text(encoding='utf-8-sig');decoder=json.JSONDecoder();rows=[]
   while text.strip():
    text=text.lstrip();row,n=decoder.raw_decode(text);rows.append(row);text=text[n:]
   return rows
  for name,pid,updates in [('writer',t['writer_pid'],1),('reader_unconfirmed',t['reader_pid'],0)]:
   meta=strict_json((root/name/'phase.json').read_bytes());rows=events(root/name/'events.json');require(meta['pid']==pid and meta['exit_code']==0 and meta['updates']==updates and {row['pid'] for row in rows}=={pid} and rows[-1]['kind']=='module_unload' and not any(row['kind']=='check_FAIL' for row in rows),'native process evidence mismatch');gpu=[row for row in rows if row['kind']=='gpu_capture'];require(gpu and all(row['ok'] and row['callbacks']==row['updates']+1 for row in gpu),'native callback evidence mismatch');require(sum(row['kind']=='session_request' and row['detail'].endswith(';executed') for row in rows)==updates,'native execution count')
  context=dict(input_sha256=sha((root/'input.bin').read_bytes()),input_effect=sha((root/'input.effect').read_bytes()),gain_effect=sha((root/'gain.effect').read_bytes()),format='rgba8_srgb_17x9_opaque');require(sha(canonical(context))==m['input_semantics_hash'],'render context hash mismatch')
  writer=strict_json((root/'writer/final.json').read_bytes());reader=strict_json((root/'reader_unconfirmed/final.json').read_bytes())
  def check_graph(graph):
   own=graph['modules']['yx_c02_context'];require(own['installation_id']==identity['installation_id'] and own['obs_context_id']==identity['obs_context_id'],'context mismatch')
   scene=next(s for s in graph['sources'] if s['uuid']==identity['obs_source_uuid']);filters=[f for f in scene.get('filters',[]) if f['id']=='c02-gpu-filter'];require(len(filters)==1 and filters[0]['enabled'] is True,'filter count');f=filters[0];s=f['settings'];require(s==dict(p4_filter_instance_id=identity['filter_instance_id'],lab_value=value,lab_revision=revision),'saved product mismatch');require(f['uuid']!=identity['filter_instance_id'],'product identity proxy')
   journal=graph['modules']['yx_c02_command_journal'];entry=journal['entries'][m['command_id']];require(journal['writer_pid']==t['writer_pid'] and entry['original_request']==m and entry['request_hash']==fingerprint and entry['result_revision']==revision and entry['result_value']==value and entry['result_state_hash']==state_hash(identity,m['input_semantics_hash'],revision,value),'journal mismatch');return entry
  entry=check_graph(writer);require(check_graph(reader)==entry,'reader journal divergence')
  w=strict_json((root/'writer/transcript.json').read_bytes())[0]['reply'];r=strict_json((root/'reader_unconfirmed/transcript.json').read_bytes())[0]['reply'];require(w['reason']=='executed' and w['updates']==1 and w['receipt']['gpu_verified'] and w['receipt']['request_hash']==fingerprint and w['receipt']['result_state_hash']==entry['result_state_hash'],'no native execution evidence')
  require(r['reason']=='saved_candidate' and r['updates']==0 and r['observed_revision']==revision and r['observed_value']==value and r['receipt']['persistence_status']=='unconfirmed' and r['receipt']['request_hash']==fingerprint and r['receipt']['gpu_verified'],'reader changed or mismatched');require(writer['modules']['yx_c02_command_journal']['server_incarnation']==w['server_incarnation'],'writer incarnation mismatch')
  pixels=(root/'writer/request-1-first.bin').read_bytes();after=(root/'reader_unconfirmed/request-1-first.bin').read_bytes();require(pixels==(root/'writer/request-1-repeat.bin').read_bytes()==after==(root/'reader_unconfirmed/request-1-repeat.bin').read_bytes(),'restart pixel mismatch');input_bytes=(root/'input.bin').read_bytes();profile=dict(format='rgba8',filters=1,source_srgb=True,filter_srgb=True);rgb,alpha=pixel_errors(input_bytes,after,profile,dict(gains=[m['payload']['a']/100],enabled=True));require(rgb<=1 and alpha==0,'CPU mismatch')
  return dict(schema='native-command-completion-v0-lab',binding=identity,command_id=m['command_id'],request_hash=fingerprint,input_semantics_hash=m['input_semantics_hash'],result=dict(revision=revision,value=value,state_hash=entry['result_state_hash']),writer_pid=t['writer_pid'],reader_pid=t['reader_pid'],evidence_hashes=t['artifacts'],persistence_scope='process_restart_readback')
 def inspect(self,query):
  report=dict(status='unknown',execution='unknown',result=None,persistence_scope='none',write_gate='blocked',may_replay=False,reason='evidence_missing_or_divergent')
  try:
   proof=self._proof(query);report.update(execution='saved_command_observed',result=proof['result'],reason='completion_missing');path=self.root/'completion.json'
   if path.exists():
    if strict_json(path.read_bytes())==proof:report.update(status='save_confirmed_process_restart',persistence_scope='process_restart_readback',reason='completion_verified')
    else:report['reason']='completion_mismatch'
  except (OSError,ValueError,KeyError,TypeError,IndexError,StopIteration,RecursionError):pass
  return report
 def confirm(self,query,*,session_can_confirm=False):
  require(type(session_can_confirm) is bool and session_can_confirm,'confirmation not authorized');proof=self._proof(query);publish_completion_record(self.root,safe_path(self.root,self.root/'completion.json'),proof);return self.inspect(query)
