"""Publication-only failure boundary; preserve validated native execution facts."""
import copy
from command_result_codec import require,ProtocolError
from native_command_completion_fault_service import NativeCommandCompletionFaultService
from restore_recovery_service import publish_completion_record
from restore_resource_registry import safe_path
class NativeCommandPublicationAttemptService(NativeCommandCompletionFaultService):
 def confirm(self,query,*,session_can_confirm=False,fault=None):
  require(type(session_can_confirm) is bool and session_can_confirm,'confirmation not authorized');require(fault is None or callable(fault),'trusted hook required')
  proof=self._proof(query) # Invalid execution/correlation proof never becomes known execution.
  try:publish_completion_record(self.root,safe_path(self.root,self.root/'completion.json'),proof,fault=fault)
  except (OSError,ProtocolError) as error:
   return dict(status='unknown',execution='saved_command_observed',result=copy.deepcopy(proof['result']),persistence_scope='none',write_gate='blocked',may_replay=False,reason='completion_record_unavailable',publication_error=dict(type=type(error).__name__,errno=getattr(error,'errno',None)))
  return self.inspect(query)
