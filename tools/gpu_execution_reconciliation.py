"""Conservative volatile-execution observer for a trusted lab bridge, never retries."""
import json
import math
import command_request_codec as request_codec
from command_result_codec import ProtocolError,require,binding,_pairs
SCHEMA='yx-color-workbench.gpu-execution-observation.v0-lab'
FIELDS={'index','pid','applied','reason','revision','update_calls','frame_time','input_ticks','filter_ticks','settings','binding','receipt'}
RECEIPT={'command_id','request_hash','execution','revision','gain','update_calls'}
def reconcile(raw,*,message,pid,index,baseline):
 report=dict(schema=SCHEMA,execution='unknown',persistence='unverified',write_gate='blocked',may_replay=False,reason='execution_evidence_unavailable')
 if raw is None:return report
 try:
  require(type(raw) in (str,bytes),'raw response required')
  def constant(_):raise ProtocolError('nonfinite')
  response=json.loads(raw,object_pairs_hook=_pairs,parse_constant=constant)
  require(type(response) is dict and set(response)==FIELDS,'invalid native response')
  request_codec.validate(message);binding(response['binding'])
  require(response['binding']==message['requested_binding']==baseline['binding'],'binding changed')
  require(type(response['pid']) is int and response['pid']==pid==baseline['pid'],'process changed')
  require(type(response['index']) is int and response['index']==index,'stale observation')
  for key in ('revision','update_calls','frame_time','input_ticks','filter_ticks'):
   require(type(response[key]) is int and response[key]>=0,'invalid counter')
  require(response['frame_time']>baseline['frame_time'] and response['input_ticks']>baseline['input_ticks'] and response['filter_ticks']>baseline['filter_ticks'],'not fresh')
  receipt=response['receipt'];require(type(receipt) is dict and set(receipt)==RECEIPT,'no command receipt')
  require(receipt['command_id']==message['command_id'] and receipt['request_hash']==request_codec.semantic_hash(message),'receipt correlation mismatch')
  require(type(receipt['revision']) is int and type(receipt['update_calls']) is int,'invalid receipt revision')
  require(type(receipt['gain']) in (int,float) and math.isfinite(receipt['gain']),'invalid receipt gain')
  require(type(response['settings']) is list and len(response['settings'])==1,'invalid live settings')
  state=response['settings'][0]
  require(type(state) is dict and set(state)=={'gain','revision','updates','settings_gain','settings_revision','gain_user_value'},'invalid callback state')
  require(type(state['gain_user_value']) is bool,'invalid user value flag')
  for key in ('revision','settings_revision','updates'):require(type(state[key]) is int and state[key]>=0,'invalid callback counter')
  for key in ('gain','settings_gain'):require(type(state[key]) in (int,float) and math.isfinite(state[key]),'invalid callback gain')
  expected_base=message['expected_revision'];before_gain=baseline['settings'][0]['gain'];before_calls=baseline['update_calls']
  if receipt['execution']=='observed_applied':
   desired_revision=expected_base+1;desired_gain=message['payload']['a']/100;desired_calls=before_calls+1
  elif receipt['execution']=='not_executed':
   desired_revision=expected_base;desired_gain=before_gain;desired_calls=before_calls
  else:raise ProtocolError('unknown execution receipt')
  require(receipt['revision']==response['revision']==state['revision']==state['settings_revision']==desired_revision,'revision divergence')
  require(receipt['gain']==state['gain']==state['settings_gain']==desired_gain,'gain divergence')
  require(receipt['update_calls']==response['update_calls']==desired_calls,'update divergence')
  require(type(state['updates']) is int and state['updates']==baseline['settings'][0]['updates']+(desired_calls-before_calls),'callback divergence')
  report.update(execution=receipt['execution'],reason='volatile_command_receipt_verified')
 except (ProtocolError,ValueError,TypeError,KeyError,IndexError,RecursionError,OverflowError):
  report['reason']='missing_malformed_or_divergent_evidence'
 return report
