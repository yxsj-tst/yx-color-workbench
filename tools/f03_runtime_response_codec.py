"""Strict v3 lab response consumer. Native evidence is distinct from loaded metadata."""
import copy,hashlib,json
import command_result_codec as result
import command_request_codec as request
SCHEMA='yx-color-workbench.native-response.v3-lab'
COMMON={'schema','version','kind','command_id','input_semantics_hash','bound_binding','request_id','request_hash','observation_available','reason','server_incarnation','connection_session_id','request_binding_generation','binding_generation','updates','request_index','write_permit','capture_ok'}
REJECTED={'schema','version','kind','request_id','command_id','reason','server_incarnation','connection_session_id','request_binding_generation','binding_generation','request_index','observation_available'}
OBS={'observed_revision','observed_value','observed_state_hash','observation_id'}
RECEIPT={'command_id','request_hash','result_revision','result_value','execution_status','persistence_status','persistence_scope','result_state_hash','gpu_verification_scope','gpu_verified'}
REASONS=set('hello executed known_receipt duplicate_receipt saved_candidate historical_unconfirmed save_confirmed_process_restart command_conflict not_found blocked blocked_readonly revision payload wrong_owner session_unavailable context_unavailable context_unknown stale_generation unregistered_identity context_inventory_conflict source_unavailable binding_mismatch observation_unavailable execution_unknown journal_unavailable saved_candidate_divergent input_or_compatibility unsupported_action unsupported_lab_payload receipt_capacity target_changed input_changed provenance_unavailable write_revoked invalid_request invalid_frame invalid_frame_length stale_session peer_exited peer_mismatch'.split())
def require(ok,message):result.require(ok,message)
def decode(raw):
 require(type(raw) is bytes and 0<len(raw)<=result.MAX_BYTES,'invalid raw response size/type')
 def constant(_):raise result.ProtocolError('nonfinite response')
 try:return json.loads(raw.decode('utf-8'),object_pairs_hook=result._pairs,parse_constant=constant)
 except (ValueError,UnicodeError,RecursionError,TypeError) as error:raise result.ProtocolError('invalid response JSON') from error

def state_hash(binding,input_hash,revision,value):
 data=dict(binding=binding,input_semantics_hash=input_hash,result_revision=revision,result_value=value)
 return hashlib.sha256(b'native-command-state-v0-lab\n'+json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def validate(raw,*,binding,input_hash):
 v=decode(raw);require(type(v) is dict,'response object required');require(v.get('schema')==SCHEMA and type(v.get('version')) is int and v['version']==3,'unknown response version')
 if v.get('kind')=='query_rejected':
  result.fields(v,REJECTED);require(v['reason'] in ('binding_mismatch','command_conflict','not_found'),'invalid query rejection reason');require(v['observation_available'] is False,'rejected query exposed observation')
  for key in ('request_id','server_incarnation','connection_session_id'):result.identifier(v[key])
  require(type(v['command_id']) is str and 1<=len(v['command_id'])<=63,'invalid command correlation')
  for key in ('request_binding_generation','binding_generation','request_index'):result.revision(v[key]);require(v[key]<=0xffffffff,'counter overflow')
  return v
 require(type(v.get('observation_available')) is bool,'observation availability missing/type')
 result.fields(v,COMMON|(OBS if v['observation_available'] else set())|({'receipt'} if 'receipt' in v else set()))
 require(v['kind'] in ('hello','command') and v['reason'] in REASONS,'unknown kind/reason');result.binding(v['bound_binding']);require(v['bound_binding']==binding,'native bound scope mismatch');result.digest(v['input_semantics_hash']);require(v['input_semantics_hash']==input_hash,'input scope mismatch')
 for key in ('server_incarnation','connection_session_id'):result.identifier(v[key])
 for key in ('request_binding_generation','binding_generation','updates','request_index'):result.revision(v[key]);require(v[key]<=0xffffffff,'counter overflow')
 for key in ('write_permit','capture_ok'):require(type(v[key]) is bool,'boolean required')
 if v['observation_available']:
  result.revision(v['observed_revision']);require(type(v['observed_value']) is int and v['observed_value'] in (0,11,22,33),'invalid observed value');result.identifier(v['observation_id']);result.digest(v['observed_state_hash']);require(v['observed_state_hash']==state_hash(binding,input_hash,v['observed_revision'],v['observed_value']),'observed hash mismatch')
 if 'receipt' in v:
  r=v['receipt'];result.fields(r,RECEIPT);require(type(r['command_id']) is str and r['command_id']==v['command_id'],'receipt command mismatch');result.digest(r['request_hash']);require(r['request_hash']==v['request_hash'],'receipt fingerprint mismatch');result.revision(r['result_revision']);require(type(r['result_value']) is int and r['result_value'] in (0,11,22,33),'invalid result value');result.digest(r['result_state_hash']);require(r['result_state_hash']==state_hash(binding,input_hash,r['result_revision'],r['result_value']),'result hash mismatch');require(type(r['gpu_verified']) is bool,'GPU boolean required')
  require(r['execution_status'] in ('native_update_applied','saved_command_observed'),'invalid execution evidence')
  confirmed=r['persistence_status']=='save_confirmed_process_restart';require(r['persistence_status'] in ('unconfirmed','save_confirmed_process_restart'),'unknown persistence');require(r['persistence_scope']==('process_restart_readback' if confirmed else 'none'),'contradictory persistence scope')
  if confirmed:require(r['execution_status']=='saved_command_observed' and r['gpu_verification_scope']=='pinned_original_result' and r['gpu_verified'],'confirmation lacks pinned evidence')
  elif r['execution_status']=='native_update_applied':require(r['gpu_verification_scope']=='native_execution' and r['gpu_verified'],'native execution evidence contradictory')
  else:require(r['gpu_verification_scope']=='current_loaded_state','candidate evidence contradictory')
 for key in ('request_id','command_id','request_hash'):require(type(v[key]) is str,'correlation field must be text')
 if v['kind']=='hello':require(v['reason']=='hello' and not v['request_id'] and not v['command_id'] and not v['request_hash'] and 'receipt' not in v and not v['capture_ok'],'invalid hello')
 else:
  require(v['reason']!='hello','command cannot be hello');result.identifier(v['request_id']);require(type(v['command_id']) is str and 1<=len(v['command_id'])<=63,'command ID missing');require(not v['observation_available'] or v['capture_ok'],'available observation lacks capture')
 return v
class ResponseGate:
 def __init__(self):self.write_gate='blocked';self.outcome='unknown';self.result=None;self.observed=None;self.last_verified=None;self.failed=False
 def fail(self):self.write_gate='blocked';self.outcome='unknown';self.result=None;self.observed=None;self.failed=True
 def consume(self,raw,*,message,hello,binding,input_hash,next_index):
  self.write_gate='blocked';self.outcome='unknown';self.result=None;self.observed=None
  try:
   require(not self.failed,'consumer latched closed');v=validate(raw,binding=binding,input_hash=input_hash);require(v['kind'] in ('command','query_rejected'),'command reply required');require(v['request_id']==message['request_id'] and v['command_id']==message['command_id'],'request/command correlation mismatch')
   for k in ('server_incarnation','connection_session_id'):require(v[k]==hello[k],'connection/epoch correlation mismatch')
   require(v['request_binding_generation']==hello['binding_generation'] and v['binding_generation']>=v['request_binding_generation'],'generation echo/regression mismatch')
   require(v['binding_generation']==v['request_binding_generation'] or not v.get('write_permit',False),'generation change granted write')
   require(v['request_index']==next_index,'response order mismatch')
   if v['kind']=='query_rejected':
    require(message['operation']=='query','query rejection for submit')
    m=dict(schema=result.SCHEMA,operation='query',request_id=message['request_id'],command_id=message['command_id'],requested_binding=copy.deepcopy(message['requested_binding']),request_status='rejected',outcome='unknown',execution_status='unknown',persistence_status='unknown',persistence_scope='none',reason='identity_mismatch' if v['reason']=='binding_mismatch' else 'evidence_incomplete_or_divergent',request_hash=None,result=None,observed=None,write_gate='blocked')
    result.validate(m);self.last_verified=copy.deepcopy(m);return v,m
   fingerprint=request.semantic_hash(message) if message['operation']=='submit' else message['expected_request_hash'];require(v['request_hash']==fingerprint,'request fingerprint mismatch')
   reason=v['reason'];r=v.get('receipt');observed=None
   if v['observation_available']:observed=dict(verified_binding=v['bound_binding'],revision=v['observed_revision'],state_hash=v['observed_state_hash'],input_semantics_hash=v['input_semantics_hash'],observation_id=v['observation_id'])
   m=dict(schema=result.SCHEMA,operation=message['operation'],request_id=message['request_id'],command_id=message['command_id'],requested_binding=copy.deepcopy(message['requested_binding']),request_status='handled',outcome='unknown',execution_status='unknown',persistence_status='unknown',persistence_scope='none',reason='no_durable_execution_evidence',request_hash=fingerprint,result=None,observed=observed,write_gate='blocked')
   if reason in ('executed','known_receipt','duplicate_receipt','save_confirmed_process_restart'):
    require(r is not None and r['gpu_verified'],'success missing receipt');confirmed=reason=='save_confirmed_process_restart';require((r['persistence_status']=='save_confirmed_process_restart')==confirmed,'reason/receipt contradiction');require(confirmed or r['execution_status']=='native_update_applied','success has only candidate evidence')
    m.update(outcome='committed' if confirmed else 'accepted',execution_status='accepted',persistence_status='confirmed' if confirmed else 'pending',persistence_scope='process_restart_readback' if confirmed else 'none',reason='completion_verified' if confirmed else 'awaiting_save_confirmation',result=dict(revision=r['result_revision'],state_hash=r['result_state_hash']))
   elif reason=='saved_candidate':require(r is not None and r['execution_status']=='saved_command_observed' and r['persistence_status']=='unconfirmed','candidate contradiction')
   elif reason in ('command_conflict','binding_mismatch'):
    require(r is None,'rejection exposed receipt');m.update(request_status='rejected',reason='identity_mismatch' if message['operation']=='query' and reason=='binding_mismatch' else 'evidence_incomplete_or_divergent',request_hash=None,observed=None)
   elif reason in ('blocked','blocked_readonly','revision','payload','target_changed','input_changed','provenance_unavailable','write_revoked','stale_generation') and message['operation']=='submit':
    require(r is None,'rejected write exposed result');m.update(outcome='rejected',execution_status='rejected',persistence_status='not_applicable',reason='verified_pre_mutation_rejection')
   else:require(r is None,'unknown outcome contains unproven receipt')
   result.validate(m);self.outcome=m['outcome'];self.result=copy.deepcopy(m['result']);self.observed=copy.deepcopy(m['observed']);self.last_verified=copy.deepcopy(m);return v,m
  except (result.ProtocolError,ValueError,KeyError,TypeError):self.fail();raise
