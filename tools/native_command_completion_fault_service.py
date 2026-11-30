"""Failure-report Adapter, preserving the normal proof/publisher implementation."""
from native_command_save_service import NativeCommandSaveService
from restore_recovery_service import strict_json
class NativeCommandCompletionFaultService(NativeCommandSaveService):
 def inspect(self,query):
  report=dict(status='unknown',execution='unknown',result=None,persistence_scope='none',write_gate='blocked',may_replay=False,reason='evidence_missing_or_divergent')
  try:proof=self._proof(query)
  except (OSError,ValueError,KeyError,TypeError,IndexError,StopIteration,RecursionError):return report
  report.update(execution='saved_command_observed',result=proof['result']);path=self.root/'completion.json'
  try:raw=path.read_bytes()
  except FileNotFoundError:report['reason']='completion_missing';return report
  except OSError:report['reason']='completion_unavailable';return report
  try:actual=strict_json(raw)
  except (ValueError,TypeError,RecursionError):report['reason']='completion_invalid';return report
  if actual!=proof:report['reason']='completion_mismatch';return report
  report.update(status='save_confirmed_process_restart',persistence_scope='process_restart_readback',reason='completion_verified');return report
