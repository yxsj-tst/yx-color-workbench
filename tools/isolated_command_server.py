"""Serialized in-memory scratch dispatcher; deliberately no OBS execution adapter.

Authority comes from the embedding test session, never from request JSON.
Receipts are volatile: no committed result, persistence or automatic replay.
"""
import copy
import hashlib
import json
import threading
import uuid

import command_request_codec as request
import command_result_codec as result


def state_hash(payload):
    return hashlib.sha256(('scratch-dispatch-state-v0\n' +
                           json.dumps(payload, sort_keys=True, separators=(',', ':'))).encode()).hexdigest()


class IsolatedCommandServer:
    def __init__(self, *, binding, input_semantics_hash, initial, revision=0):
        result.binding(binding)
        result.digest(input_semantics_hash)
        result.revision(revision)
        result.fields(initial, {'a', 'b'})
        for value in initial.values():
            result.require(type(value) is int and 0 <= value <= 100, 'invalid initial state')
        self._binding = copy.deepcopy(binding)
        self._input = input_semantics_hash
        self._state = copy.deepcopy(initial)
        self._revision = revision
        self._receipts = {}
        self._lock = threading.Lock()
        self.mutation_count = 0

    def inspect(self):
        with self._lock:
            return copy.deepcopy(dict(state=self._state, revision=self._revision,
                                      receipts=self._receipts, mutation_count=self.mutation_count))

    def dispatch(self, raw, *, session_can_read=False, session_can_write=False):
        # A malformed request raises before inspecting or changing server state.
        message = request.decode(raw)
        result.require(type(session_can_read) is bool and type(session_can_write) is bool,
                       'session authority must be explicit booleans')
        with self._lock:
            return result.encode(self._handle(message, session_can_read, session_can_write))

    def _handle(self, message, can_read, can_write):
        submit = message['operation'] == 'submit'
        response = dict(schema=result.SCHEMA, operation=message['operation'],
                        request_id=message['request_id'], command_id=message['command_id'],
                        requested_binding=copy.deepcopy(message['requested_binding']),
                        request_status='rejected', outcome='rejected' if submit else 'unknown',
                        execution_status='rejected' if submit else 'unknown',
                        persistence_status='not_applicable' if submit else 'unknown',
                        persistence_scope='none', reason='verified_pre_mutation_rejection' if submit
                        else 'evidence_incomplete_or_divergent', request_hash=None,
                        result=None, observed=None, write_gate='blocked')
        # Check session and identity before exposing any target data or receipt.
        if not can_read or message['requested_binding'] != self._binding:
            if not submit and can_read:
                response['reason'] = 'identity_mismatch'
            return response
        command = message['command_id']
        receipt = self._receipts.get(command)
        if not submit:
            # A wrong digest must not reveal another command's result or observation.
            if receipt and message['expected_request_hash'] != receipt['request_hash']:
                return response
            response.update(request_status='handled', reason='no_durable_execution_evidence')
        else:
            if not can_write:
                return response
            if message['action'] != 'set_scratch':
                return response  # Restore requires the separate resource-backed OBS adapter.
            digest = request.semantic_hash(message)
            if receipt:
                if receipt['request_hash'] != digest:
                    return response
                # Same scoped intent returns its original receipt before checking a
                # now-stale base revision; never reapplies the mutation.
            else:
                if (message['input_semantics_hash'] != self._input or
                        message['compatibility'] != request.COMPATIBILITY or
                        message['expected_revision'] != self._revision or self._revision == 2**63-1):
                    return response
                new_state = copy.deepcopy(message['payload'])
                receipt = dict(request_hash=digest,
                               result=dict(revision=self._revision + 1, state_hash=state_hash(new_state)))
                self._state = new_state
                self._revision += 1
                self._receipts[command] = receipt
                self.mutation_count += 1
        if receipt:
            response.update(request_status='handled', outcome='accepted', execution_status='accepted',
                            persistence_status='pending', reason='awaiting_save_confirmation',
                            request_hash=receipt['request_hash'], result=copy.deepcopy(receipt['result']))
        response['observed'] = dict(verified_binding=copy.deepcopy(self._binding),
                                   revision=self._revision, state_hash=state_hash(self._state),
                                   input_semantics_hash=self._input, observation_id=str(uuid.uuid4()))
        return response
