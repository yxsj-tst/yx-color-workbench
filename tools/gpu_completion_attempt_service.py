"""CR06 lab publication boundary; reuse GPU proof and the shared NTFS publisher."""
import copy
from pathlib import Path
import command_request_codec as request
from command_result_codec import require,ProtocolError
from gpu_command_save_service import GPUCommandSaveService
from restore_resource_registry import safe_path
from restore_recovery_service import publish_completion_record
class GPUCompletionAttemptService(GPUCommandSaveService):
 def confirm(self,observed,*,query,reader_pid,reader_returncode,reader_prefix,session_can_confirm=False,fault=None):
  require(type(session_can_confirm) is bool and session_can_confirm,'confirmation not authorized')
  require(fault is None or callable(fault),'fault hook must be a trusted callable')
  request.validate(query);t=self._ticket();m=t['original_request']
  require(query['operation']=='query' and query['requested_binding']==m['requested_binding'] and query['command_id']==m['command_id'] and query['expected_request_hash']==request.semantic_hash(m),'confirmation scope')
  proof=self._proof(t,observed,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
  # Only publication errors enter this boundary. Invalid execution proof is not
  # relabeled as known execution, and an exception never triggers a second write.
  try:
   publish_completion_record(t['root'],safe_path(t['root'],Path(t['root'])/'completion.json'),proof,fault=fault)
  except (OSError,ProtocolError) as error:
   return dict(schema='gpu-command-save-observation-v0-lab',status='unknown',execution='saved_command_observed',result=copy.deepcopy(proof['result']),persistence_scope='none',write_gate='blocked',may_replay=False,reason='completion_record_unavailable',publication_error=dict(type=type(error).__name__,errno=getattr(error,'errno',None)))
  return self.inspect(observed,query=query,reader_pid=reader_pid,reader_returncode=reader_returncode,reader_prefix=reader_prefix)
