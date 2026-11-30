"""Read-only lab historical result + independent current GPU observation."""
import copy
from pathlib import Path
import command_request_codec as request
from command_result_codec import require
from gpu_command_save_service import GPUCommandSaveService,sha
from restore_recovery_service import canonical,strict_json
from restore_resource_registry import safe_path

def seal_history(service,observed,*,query,reader_pid,reader_returncode,reader_prefix,archive_path,session_can_archive=False):
 require(type(session_can_archive) is bool and session_can_archive,'history archive not authorized')
 report=service.inspect(observed,query=query,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
 require(report['status']=='save_confirmed_process_restart','history not confirmed')
 t=service._ticket();path=safe_path(t['root'],archive_path)
 index=dict(schema='gpu-history-index-v0-lab',ticket_path=str(service.ticket_path.absolute()),ticket_pin=service.pin,archived_observation=copy.deepcopy(observed),archived_reader_pid=reader_pid,archived_reader_returncode=reader_returncode,archived_reader_prefix=str(Path(reader_prefix).absolute()),completion_sha256=sha((Path(t['root'])/'completion.json').read_bytes()),result=report['result'])
 raw=canonical(index)
 with path.open('xb') as output:output.write(raw)
 return sha(raw)

class HistoricalGPUQueryService:
 def __init__(self,archive_path,*,archive_pin,expected_message,current_service):
  request.validate(expected_message);self.message=copy.deepcopy(expected_message);self.path=Path(archive_path);self.pin=archive_pin;self.current=current_service
 def _history_proof(self):
  raw=self.path.read_bytes();require(sha(raw)==self.pin,'history index changed');index=strict_json(raw);require(index['schema']=='gpu-history-index-v0-lab','history schema')
  service=GPUCommandSaveService(index['ticket_path'],ticket_pin=index['ticket_pin']);t=service._ticket();safe_path(t['root'],self.path)
  require(t['original_request']==self.message,'different historical command')
  proof=service._proof(t,index['archived_observation'],reader_pid=index['archived_reader_pid'],reader_returncode=index['archived_reader_returncode'],reader_prefix=index['archived_reader_prefix'])
  completion=(Path(t['root'])/'completion.json').read_bytes()
  require(sha(completion)==index['completion_sha256'] and strict_json(completion)==proof and index['result']==proof['result'],'historical completion invalid')
  return proof
 def inspect(self,*,query,current_observation,reader_pid,reader_returncode,reader_prefix):
  result=dict(schema='gpu-historical-query-v0-lab',status='unknown',result=None,observed=None,persistence_scope='none',write_gate='blocked',may_replay=False,reason='historical_evidence_unavailable')
  try:
   request.validate(query);m=self.message
   require(query['operation']=='query' and query['requested_binding']==m['requested_binding'] and query['command_id']==m['command_id'] and query['expected_request_hash']==request.semantic_hash(m),'query correlation')
  except (ValueError,TypeError,KeyError):return result
  # Current readback is independently validated; never borrow archived observations.
  try:
   t=self.current._ticket();require(t['original_request']['requested_binding']==m['requested_binding'] and t['original_request']['input_semantics_hash']==m['input_semantics_hash'],'current scope changed')
   require(current_observation is not None,'current observation unavailable')
   proof=self.current._proof(t,current_observation,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
   require(proof['result']['revision']>=m['expected_revision']+1,'current revision regressed')
   result['observed']=dict(verified_binding=copy.deepcopy(m['requested_binding']),revision=proof['result']['revision'],state_hash=proof['result']['state_hash'],input_semantics_hash=m['input_semantics_hash'],gain=current_observation['settings'][0]['gain'],reader_pid=reader_pid)
  except (OSError,ValueError,KeyError,TypeError,IndexError,RecursionError):pass
  try:
   proof=self._history_proof();result.update(status='historical_save_confirmed_process_restart',result=copy.deepcopy(proof['result']),persistence_scope='process_restart_readback',reason='historical_verified_current_independent' if result['observed'] is not None else 'historical_verified_current_unavailable')
  except (OSError,ValueError,KeyError,TypeError,IndexError,RecursionError):pass
  return result
