"""Readonly control-session candidate over a recorded observation provider.

No OBS calls, write dispatcher, authority from JSON or production peer identity.
Transport authentication is supplied by the lab adapter, not this state model.
"""
import copy
import json
import uuid

from command_result_codec import (MAX_BYTES, ProtocolError, _pairs, binding, fields,
                                  identifier, require, digest, revision, validate as validate_result)

SCHEMA = 'yx-color-workbench.control-session.v0-lab'
VERSION = 1
OBSERVATION_KINDS = ('recorded_test_observation', 'live_obs_settings_observation')


def encode(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    require(len(raw) <= MAX_BYTES, 'control frame too large')
    return raw


def decode(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, 'invalid control frame')
    def constant(_):
        raise ProtocolError('non-finite frame')
    try:
        return json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ProtocolError('malformed control frame') from exc


def validate_reply(raw, *, request_id, operation, session_id=None, server_instance_id=None, binding_epoch=None,
                   expected_binding=None, expected_input_hash=None, expected_kind='recorded_test_observation'):
    value = decode(raw)
    fields(value, {'schema', 'request_id', 'server_instance_id', 'session_id', 'binding_epoch',
                   'status', 'reason', 'write_gate', 'payload'})
    require(value['schema'] == SCHEMA and value['write_gate'] == 'blocked', 'unsupported reply or write grant')
    for key in ('request_id', 'server_instance_id', 'session_id'):
        identifier(value[key])
    require(value['request_id'] == request_id, 'reply request mismatch')
    if session_id is not None:
        require(value['session_id'] == session_id, 'reply session mismatch')
    if server_instance_id is not None:
        require(value['server_instance_id'] == server_instance_id, 'reply server mismatch')
    allowed = {'hello': ('negotiated',), 'bind': ('readonly_bound', 'rejected'), 'observe': ('observation', 'rejected')}
    require(operation in allowed and value['status'] in allowed[operation], 'reply status contradicts operation')
    status, payload = value['status'], value['payload']
    if status == 'rejected':
        require(value['binding_epoch'] is None and payload is None and value['reason'] in
                ('observation_unavailable', 'binding_mismatch', 'binding_or_input_changed'), 'invalid rejection')
        return value
    require(value['reason'] == 'none', 'unexpected success reason')
    if status == 'negotiated':
        require(value['binding_epoch'] is None, 'hello cannot inherit binding')
        fields(payload, {'version', 'allowed_operations', 'observation_kind'})
        require(type(payload['version']) is int and payload['version'] == VERSION and
                payload['allowed_operations'] == ['bind', 'observe'], 'unexpected capabilities')
    else:
        identifier(value['binding_epoch'])
        if status == 'readonly_bound':
            fields(payload, {'binding', 'input_semantics_hash', 'observation_kind'})
            binding(payload['binding']); digest(payload['input_semantics_hash'])
            if expected_binding is not None:
                require(payload['binding'] == expected_binding, 'reply belongs to foreign binding')
        else:
            require(value['binding_epoch'] == binding_epoch, 'reply binding epoch mismatch')
            fields(payload, {'observation', 'observation_kind'})
            observed = payload['observation']
            fields(observed, {'verified_binding', 'revision', 'state_hash', 'input_semantics_hash', 'observation_id'})
            binding(observed['verified_binding']); revision(observed['revision'])
            digest(observed['state_hash']); digest(observed['input_semantics_hash']); identifier(observed['observation_id'])
            if expected_binding is not None:
                require(observed['verified_binding'] == expected_binding, 'observation belongs to foreign binding')
            if expected_input_hash is not None:
                require(observed['input_semantics_hash'] == expected_input_hash, 'observation input changed')
    require(expected_kind in OBSERVATION_KINDS and payload['observation_kind'] == expected_kind, 'unexpected observation source')
    return value


class RecordedObservation:
    kind = 'recorded_test_observation'
    def __init__(self, command_result):
        validate_result(command_result)
        self.snapshot = copy.deepcopy(command_result['observed'])
        self.reads = 0

    def read(self):
        self.reads += 1
        return copy.deepcopy(self.snapshot)


class ReadonlySession:
    def __init__(self, provider, *, server_instance_id):
        identifier(server_instance_id)
        self.provider = provider
        require(provider.kind in OBSERVATION_KINDS, 'unsupported observation provider')
        self.kind = provider.kind
        self.server_instance_id = server_instance_id
        self.session_id = str(uuid.uuid4())
        self.state = 'new'
        self.bound = None
        self.epoch = None
        self.input_hash = None
        self.seen = set()

    def close(self):
        self.state = 'closed'
        self.bound = self.epoch = self.input_hash = None

    def handle(self, raw):
        try:
            return encode(self._handle(decode(raw)))
        except (ValueError, KeyError, TypeError, RecursionError):
            self.close()
            raise ProtocolError('session closed on invalid request')

    def _reply(self, message, status, *, reason='none', payload=None):
        return dict(schema=SCHEMA, request_id=message['request_id'], server_instance_id=self.server_instance_id,
                    session_id=self.session_id, binding_epoch=self.epoch, status=status, reason=reason,
                    write_gate='blocked', payload=payload)

    def _invalidate(self):
        self.state = 'negotiated'
        self.bound = self.epoch = self.input_hash = None

    def _handle(self, message):
        require(self.state != 'closed', 'session already closed')
        require(type(message) is dict, 'control request must be object')
        require(message.get('schema') == SCHEMA, 'unsupported control schema')
        operation = message.get('operation')
        require(type(operation) is str and operation in ('hello', 'bind', 'observe'), 'operation not permitted')
        common = {'schema', 'operation', 'request_id'}
        extra = {'versions'} if operation == 'hello' else {'session_id', 'server_instance_id'}
        if operation == 'bind':
            extra |= {'requested_binding'}
        elif operation == 'observe':
            extra |= {'binding_epoch'}
        fields(message, common | extra)
        identifier(message['request_id'])
        require(len(self.seen) < 128 and message['request_id'] not in self.seen, 'reused request or session budget exceeded')
        self.seen.add(message['request_id'])
        if operation == 'hello':
            versions = message['versions']
            require(self.state == 'new', 'hello already negotiated')
            require(type(versions) is list and 1 <= len(versions) <= 4 and
                    all(type(v) is int and v > 0 for v in versions) and
                    len(set(versions)) == len(versions) and VERSION in versions, 'no compatible version')
            self.state = 'negotiated'
            return self._reply(message, 'negotiated', payload=dict(version=VERSION,
                allowed_operations=['bind', 'observe'], observation_kind=self.kind))
        identifier(message['session_id']); identifier(message['server_instance_id'])
        require(self.state != 'new' and message['session_id'] == self.session_id and
                message['server_instance_id'] == self.server_instance_id, 'stale session or server incarnation')
        if operation == 'bind':
            binding(message['requested_binding'])
            self._invalidate()  # A failed new bind cannot retain an older binding.
            observed = self.provider.read()
            if observed is None:
                return self._reply(message, 'rejected', reason='observation_unavailable')
            if observed['verified_binding'] != message['requested_binding']:
                return self._reply(message, 'rejected', reason='binding_mismatch')
            self.bound = copy.deepcopy(observed['verified_binding'])
            self.input_hash = observed['input_semantics_hash']
            self.epoch = str(uuid.uuid4())
            self.state = 'readonly_bound'
            return self._reply(message, 'readonly_bound', payload=dict(binding=self.bound,
                               input_semantics_hash=self.input_hash, observation_kind=self.kind))
        identifier(message['binding_epoch'])
        require(self.state == 'readonly_bound' and message['binding_epoch'] == self.epoch, 'stale or missing binding')
        observed = self.provider.read()
        if observed is None:
            self._invalidate()
            return self._reply(message, 'rejected', reason='observation_unavailable')
        if observed['verified_binding'] != self.bound or observed['input_semantics_hash'] != self.input_hash:
            self._invalidate()
            return self._reply(message, 'rejected', reason='binding_or_input_changed')
        # Preserve recorded observation_id; never fabricate a fresh live reading.
        return self._reply(message, 'observation', payload=dict(observation=observed,
                           observation_kind=self.kind))
