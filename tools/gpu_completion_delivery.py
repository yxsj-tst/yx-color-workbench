"""Correlated lab delivery receiver: loss never implies failure or permits replay."""
import copy
import command_request_codec as request
from command_result_codec import fields,require,digest,revision
from restore_recovery_service import strict_json
SCHEMA='gpu-completion-delivery-v0-lab'
PAYLOAD_FIELDS={'schema','status','execution','result','persistence_scope','write_gate','may_replay','reason'}
class CompletionDeliveryGate:
 def __init__(self,query):
  request.validate(query);require(query['operation']=='query','query scope required');self.scope=copy.deepcopy(query);self.known_result=None
 def consume(self,raw,*,query,operation):
  report=dict(schema='gpu-command-save-observation-v0-lab',status='unknown',execution='unknown',result=None,persistence_scope='none',write_gate='blocked',may_replay=False,reason='delivery_unavailable')
  try:
   request.validate(query);require(query['operation']=='query' and operation in ('query','confirm'),'invalid delivery operation')
   require(all(query[k]==self.scope[k] for k in ('command_id','requested_binding','expected_request_hash')),'foreign query scope')
  except (ValueError,KeyError,TypeError):return report
  if self.known_result is not None:report.update(execution='saved_command_observed',result=copy.deepcopy(self.known_result))
  if raw is None:return report
  try:
   require(type(raw) is bytes,'raw delivery bytes required');message=strict_json(raw)
   fields(message,{'schema','operation','request_id','command_id','requested_binding','expected_request_hash','payload'})
   require(message['schema']==SCHEMA and message['operation']==operation,'delivery schema/operation')
   require(all(message[k]==query[k] for k in ('request_id','command_id','requested_binding','expected_request_hash')),'delivery correlation')
   p=message['payload'];fields(p,PAYLOAD_FIELDS)
   require(p['schema']=='gpu-command-save-observation-v0-lab' and p['status'] in ('unknown','save_confirmed_process_restart'),'payload schema/status')
   require(p['write_gate']=='blocked' and p['may_replay'] is False,'delivery cannot grant writes')
   require(p['execution'] in ('unknown','saved_command_observed') and type(p['reason']) is str,'execution/reason label')
   if p['result'] is not None:
    fields(p['result'],{'revision','state_hash'});revision(p['result']['revision']);digest(p['result']['state_hash']);require(p['execution']=='saved_command_observed','result without execution')
   else:require(p['execution']=='unknown','known execution without result')
   require(p['persistence_scope']==('process_restart_readback' if p['status']=='save_confirmed_process_restart' else 'none'),'scope contradiction')
   if p['status']=='save_confirmed_process_restart':require(p['result'] is not None,'confirmation without result')
   if self.known_result is not None and p['result'] is not None:require(self.known_result==p['result'],'same command result changed')
   if p['result'] is not None:self.known_result=copy.deepcopy(p['result'])
   result=copy.deepcopy(p)
   if result['result'] is None and self.known_result is not None:result.update(execution='saved_command_observed',result=copy.deepcopy(self.known_result))
   return result
  except (OSError,ValueError,KeyError,TypeError,IndexError,RecursionError):
   report['reason']='malformed_or_uncorrelated_delivery';return report
