"""Strict recovery-profile response codec. No OBS calls and no retry actions.

This experimental profile accepts only a blocked write gate. Production ready
authorization and request parsing are deliberately outside this module.
"""
import copy
import json
import re
import uuid

SCHEMA='yx-color-workbench.command-result.v0-draft'
MAX_BYTES=65536
FIELDS={'schema','operation','request_id','command_id','requested_binding','request_status','outcome',
        'execution_status','persistence_status','persistence_scope','reason','request_hash','result','observed','write_gate'}
BINDING={'installation_id','obs_context_id','obs_source_uuid','filter_instance_id'}
REASONS={'awaiting_save_confirmation','completion_verified','completion_record_unavailable',
         'save_confirmation_unavailable','saved_state_without_completion_record','no_durable_execution_evidence',
         'identity_mismatch','evidence_incomplete_or_divergent','saved_live_state_divergence',
         'invalid_completion_evidence','verified_pre_mutation_rejection','binding_changed'}


class ProtocolError(ValueError):pass


def require(condition,message):
    if not condition:raise ProtocolError(message)


def fields(value,expected):
    require(type(value) is dict and set(value)==expected,'missing or unexpected fields')


def identifier(value):
    require(type(value) is str,'UUID must be text')
    try:canonical=str(uuid.UUID(value))
    except (ValueError,AttributeError) as exc:raise ProtocolError('invalid UUID') from exc
    require(value==canonical,'UUID must be canonical')


def binding(value):
    fields(value,BINDING)
    for item in value.values():identifier(item)


def digest(value):require(type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None,'invalid SHA256')
def revision(value):require(type(value) is int and 0<=value<=2**63-1,'invalid revision')


def validate(message):
    fields(message,FIELDS)
    require(message['schema']==SCHEMA,'unsupported schema')
    require(message['operation'] in ('submit','query'),'invalid operation')
    identifier(message['request_id'])
    require(type(message['command_id']) is str and re.fullmatch('[A-Za-z0-9_-]{1,63}',message['command_id']) is not None,'invalid command ID')
    binding(message['requested_binding'])
    require(message['request_status'] in ('handled','rejected'),'invalid request status')
    require(message['outcome'] in ('accepted','committed','rejected','unknown'),'invalid outcome')
    require(message['execution_status'] in ('accepted','rejected','unknown'),'invalid execution status')
    require(message['persistence_status'] in ('pending','confirmed','unknown','not_applicable'),'invalid persistence status')
    require(message['persistence_scope'] in ('none','process_restart_readback'),'unsupported persistence scope')
    require(type(message['reason']) is str and message['reason'] in REASONS,'unsupported reason')
    require(message['write_gate']=='blocked','recovery profile cannot grant ready')
    if message['request_hash'] is not None:digest(message['request_hash'])
    if message['execution_status']=='accepted':
        fields(message['result'],{'revision','state_hash'})
        revision(message['result']['revision']);digest(message['result']['state_hash'])
        require(message['request_hash'] is not None,'accepted result lacks verified request hash')
    else:require(message['result'] is None,'unverified execution cannot expose result')
    if message['observed'] is not None:
        observation=message['observed']
        fields(observation,{'verified_binding','revision','state_hash','input_semantics_hash','observation_id'})
        binding(observation['verified_binding'])
        require(observation['verified_binding']==message['requested_binding'],'observation belongs to another target')
        revision(observation['revision']);digest(observation['state_hash']);digest(observation['input_semantics_hash'])
        identifier(observation['observation_id'])
    outcome=message['outcome'];execution=message['execution_status'];persistence=message['persistence_status']
    if outcome=='accepted':require(execution=='accepted' and persistence=='pending','contradictory acceptance')
    elif outcome=='committed':require(execution=='accepted' and persistence=='confirmed','unproven commitment')
    elif outcome=='rejected':require(message['operation']=='submit' and execution=='rejected' and persistence=='not_applicable','unproven rejection')
    else:require(execution in ('accepted','unknown') and persistence=='unknown','contradictory unknown')
    require((message['persistence_scope']=='process_restart_readback')==(outcome=='committed'),'scope contradicts outcome')
    if outcome in ('accepted','committed') and message['observed'] is not None:
        require(message['observed']['revision']>=message['result']['revision'],'current revision regressed behind acknowledged result')
        if message['observed']['revision']==message['result']['revision']:
            require(message['observed']['state_hash']==message['result']['state_hash'],'same revision has conflicting state hashes')
    if message['operation']=='query' and message['request_status']=='rejected':
        require(outcome=='unknown' and execution=='unknown','query rejection cannot reject prior command')
        require(message['observed'] is None and message['result'] is None and message['request_hash'] is None,'foreign target data leak')
    if message['request_status']=='rejected':require(outcome in ('rejected','unknown'),'rejected request cannot claim success')
    reason=message['reason']
    if reason=='completion_verified':require(outcome=='committed','completion reason contradicts outcome')
    elif reason=='awaiting_save_confirmation':require(outcome=='accepted','pending reason contradicts outcome')
    elif reason=='verified_pre_mutation_rejection':require(outcome=='rejected','rejection reason contradicts outcome')
    elif reason=='identity_mismatch':require(message['operation']=='query' and message['request_status']=='rejected','identity reason contradicts request status')
    elif reason in ('completion_record_unavailable','save_confirmation_unavailable','saved_state_without_completion_record'):
        require(outcome=='unknown' and execution=='accepted','known execution fact missing')
    else:require(outcome=='unknown','uncertainty reason contradicts outcome')
    return message


def _pairs(pairs):
    result={}
    for key,value in pairs:
        require(key not in result,'duplicate JSON key')
        result[key]=value
    return result


def decode(raw):
    require(type(raw) in (str,bytes),'response must be UTF-8 JSON')
    try:
        encoded=raw.encode('utf-8') if type(raw) is str else raw
        require(len(encoded)<=MAX_BYTES,'response too large')
        text=encoded.decode('utf-8',errors='strict')
        def constant(_):raise ProtocolError('non-finite JSON constant')
        message=json.loads(text,object_pairs_hook=_pairs,parse_constant=constant)
        return validate(message)
    except (UnicodeError,json.JSONDecodeError,RecursionError,TypeError) as exc:
        raise ProtocolError('malformed response') from exc


def encode(message):
    validate(message)
    text=json.dumps(message,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))
    require(len(text.encode('utf-8'))<=MAX_BYTES,'response too large')
    return text


class RecoveryResultGate:
    def __init__(self):
        self.write_gate='blocked';self.result=None;self.observed=None;self.observation_is_current=False

    def consume(self,raw,*,request_id,command_id,requested_binding,expected_request_hash=None):
        self.write_gate='blocked';self.observation_is_current=False
        message=decode(raw)
        require(message['request_id']==request_id and message['command_id']==command_id,'response correlation mismatch')
        require(message['requested_binding']==requested_binding,'requested target correlation mismatch')
        if expected_request_hash is not None and message['request_hash'] is not None:
            require(message['request_hash']==expected_request_hash,'request digest correlation mismatch')
        self.result=copy.deepcopy(message['result'])
        self.observed=copy.deepcopy(message['observed'])
        self.observation_is_current=self.observed is not None
        return message
