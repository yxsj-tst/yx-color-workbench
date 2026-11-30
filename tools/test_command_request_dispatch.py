"""Request-to-response tests against volatile integer state; never starts OBS."""
import copy
from concurrent.futures import ThreadPoolExecutor
import json
import unittest
import uuid

import command_request_codec as request
from command_result_codec import ProtocolError, RecoveryResultGate, decode
from isolated_command_server import IsolatedCommandServer
from obs_request_adapter import prepare_batch


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.binding = {key: str(uuid.uuid4()) for key in
                        ('installation_id', 'obs_context_id', 'obs_source_uuid', 'filter_instance_id')}
        self.server = IsolatedCommandServer(binding=self.binding, input_semantics_hash='a'*64,
                                            initial={'a': 10, 'b': 20}, revision=2)
        self.message = dict(schema=request.SCHEMA, operation='submit', request_id=str(uuid.uuid4()),
                            command_id='edit1', requested_binding=copy.deepcopy(self.binding),
                            input_semantics_hash='a'*64, compatibility=copy.deepcopy(request.COMPATIBILITY),
                            expected_revision=2, action='set_scratch', payload={'a': 30, 'b': 40})

    def send(self, message=None, **authority):
        message = message or self.message
        return decode(self.server.dispatch(request.encode(message),
                      **(dict(session_can_read=True, session_can_write=True) | authority)))

    def query(self, digest=None, command='edit1'):
        return dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()),
                    command_id=command, requested_binding=copy.deepcopy(self.binding),
                    expected_request_hash=digest or request.semantic_hash(self.message))

    def test_end_to_end_acceptance_and_client_correlation(self):
        response = self.send()
        gate = RecoveryResultGate()
        gate.consume(json.dumps(response), request_id=self.message['request_id'], command_id='edit1',
                     requested_binding=self.binding, expected_request_hash=request.semantic_hash(self.message))
        self.assertEqual((response['outcome'], response['persistence_status'], gate.write_gate),
                         ('accepted', 'pending', 'blocked'))
        self.assertEqual(self.server.inspect()['state'], {'a': 30, 'b': 40})

    def test_repeated_semantics_with_new_request_id_never_reapply(self):
        original = self.send()
        retry = copy.deepcopy(self.message)
        retry['request_id'] = str(uuid.uuid4())
        repeated = self.send(retry)
        self.assertEqual(original['result'], repeated['result'])
        self.assertEqual(repeated['request_id'], retry['request_id'])
        self.assertEqual(self.server.inspect()['mutation_count'], 1)

    def test_conflict_preserves_original_receipt(self):
        accepted = self.send()
        changed = copy.deepcopy(self.message)
        changed['payload']['a'] = 31
        before = self.server.inspect()
        self.assertEqual(self.send(changed)['outcome'], 'rejected')
        self.assertEqual(self.server.inspect(), before)
        self.assertEqual(self.send(self.query())['result'], accepted['result'])

    def test_query_never_mutates_and_wrong_hash_leaks_nothing(self):
        self.send()
        before = self.server.inspect()
        for query in (self.query(), self.query('b'*64), self.query(command='absent')):
            response = self.send(query, session_can_write=False)
            if query['expected_request_hash'] == 'b'*64:
                self.assertEqual(response['request_status'], 'rejected')
                for field in ('observed', 'result', 'request_hash'):
                    self.assertIsNone(response[field])
            if query['command_id'] == 'absent':
                self.assertEqual(response['outcome'], 'unknown')
                self.assertIsNone(response['result'])
            self.assertEqual(self.server.inspect(), before)

    def test_all_identity_components_and_authority_rejected_without_mutation(self):
        for field in self.binding:
            for operation in ('submit', 'query'):
                message = copy.deepcopy(self.message) if operation == 'submit' else self.query()
                message['requested_binding'][field] = str(uuid.uuid4())
                response = self.send(message)
                self.assertEqual(response['request_status'], 'rejected')
                self.assertIsNone(response['observed'])
        for authority in (dict(session_can_read=False), dict(session_can_write=False)):
            self.assertEqual(self.send(**authority)['outcome'], 'rejected')
        raw = self.server.dispatch(request.encode(self.message))
        self.assertEqual(decode(raw)['outcome'], 'rejected')
        self.assertEqual(self.server.inspect()['mutation_count'], 0)

    def test_admission_checks_input_compatibility_and_base(self):
        variants = [('input_semantics_hash', 'b'*64), ('expected_revision', 1),
                    ('compatibility', {'parameter_schema': 'future', 'algorithm': 'no-render-v0'}),
                    ('compatibility', {'parameter_schema': 'scratch-product-v0', 'algorithm': 'future'})]
        before = self.server.inspect()
        for field, value in variants:
            message = copy.deepcopy(self.message)
            message[field] = value
            self.assertEqual(self.send(message)['outcome'], 'rejected')
            self.assertEqual(self.server.inspect(), before)

    def test_untrusted_authority_and_paths_rejected_before_dispatch(self):
        before = self.server.inspect()
        for field in ('role', 'confirmed', 'session_can_write', 'path', 'snapshot', 'request_hash'):
            message = copy.deepcopy(self.message)
            message[field] = 'technician'
            with self.assertRaises(ProtocolError):
                self.server.dispatch(json.dumps(message), session_can_read=True, session_can_write=True)
        self.assertEqual(self.server.inspect(), before)

    def test_strict_field_types_and_unknown_schemas(self):
        variants = [('expected_revision', True), ('expected_revision', 2.0), ('expected_revision', -1),
                    ('expected_revision', 2**63), ('schema', 'future'), ('operation', []),
                    ('action', 'restore'), ('command_id', '../file'), ('input_semantics_hash', 'A'*64),
                    ('payload', {'a': True, 'b': 20}), ('payload', {'a': 1.0, 'b': 20}),
                    ('payload', {'a': -1, 'b': 20}), ('payload', {'a': 101, 'b': 20}),
                    ('payload', {'a': 1, 'b': 20, 'role': 'technician'}),
                    ('compatibility', {'parameter_schema': 'scratch-product-v0'})]
        for field, value in variants:
            message = copy.deepcopy(self.message)
            message[field] = value
            with self.assertRaises(ProtocolError, msg=field):
                self.server.dispatch(json.dumps(message))
        self.assertEqual(self.server.inspect()['mutation_count'], 0)

    def test_malformed_json_is_fail_closed(self):
        raw = request.encode(self.message)
        bodies = [raw[:-1], raw+raw, raw.replace('"a":30', '"a":30,"a":31'),
                  raw.replace('"a":30', '"a":NaN'), raw.replace('"a":30', '"a":Infinity'),
                  b'\xff', ' '*65537, '['*1100+'0'+']'*1100, 'null']
        for body in bodies:
            with self.assertRaises(ProtocolError):
                self.server.dispatch(body, session_can_read=True, session_can_write=True)
        self.assertEqual(self.server.inspect()['mutation_count'], 0)

    def test_hash_covers_semantics_but_not_request_or_command_id(self):
        expected = request.semantic_hash(self.message)
        reordered = json.loads(json.dumps(self.message, sort_keys=True))
        reordered['request_id'] = str(uuid.uuid4())
        reordered['command_id'] = 'another'
        self.assertEqual(request.semantic_hash(reordered), expected)
        for field, value in [('expected_revision', 3), ('input_semantics_hash', 'b'*64),
                             ('payload', {'a': 31, 'b': 40}),
                             ('compatibility', {'parameter_schema': 'future', 'algorithm': 'no-render-v0'})]:
            message = copy.deepcopy(self.message)
            message[field] = value
            self.assertNotEqual(request.semantic_hash(message), expected)
        for field in self.binding:
            message = copy.deepcopy(self.message)
            message['requested_binding'][field] = str(uuid.uuid4())
            self.assertNotEqual(request.semantic_hash(message), expected)

    def test_old_receipt_is_separate_from_current_observation(self):
        accepted = self.send()
        next_message = copy.deepcopy(self.message)
        next_message.update(command_id='edit2', request_id=str(uuid.uuid4()), expected_revision=3,
                            payload={'a': 50, 'b': 60})
        self.send(next_message)
        response = self.send(self.query())
        self.assertEqual(response['result'], accepted['result'])
        self.assertEqual((response['result']['revision'], response['observed']['revision']), (3, 4))
        self.assertEqual(response['outcome'], 'accepted')  # Never fabricates committed.

    def test_same_base_concurrent_submissions_only_one_mutation(self):
        messages = []
        for i in range(12):
            message = copy.deepcopy(self.message)
            message.update(command_id=f'edit{i}', request_id=str(uuid.uuid4()))
            messages.append(message)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(self.send, messages))
        self.assertEqual(sum(r['outcome'] == 'accepted' for r in responses), 1)
        self.assertEqual(self.server.inspect()['mutation_count'], 1)

    def test_revision_overflow(self):
        self.server = IsolatedCommandServer(binding=self.binding, input_semantics_hash='a'*64,
                                            initial={'a': 10, 'b': 20}, revision=2**63-1)
        self.message['expected_revision'] = 2**63-1
        self.assertEqual(self.send()['outcome'], 'rejected')
        self.assertEqual(self.server.inspect()['mutation_count'], 0)

    def test_recreated_server_without_receipt_does_not_infer_execution(self):
        self.send()
        previous = self.server.inspect()
        self.server = IsolatedCommandServer(binding=self.binding, input_semantics_hash='a'*64,
                                            initial=previous['state'], revision=previous['revision'])
        self.assertEqual(self.send(self.query())['outcome'], 'unknown')
        self.assertEqual(self.server.inspect()['mutation_count'], 0)
        # Same old request cannot silently replay on reconstructed state.
        self.assertEqual(self.send()['outcome'], 'rejected')

    def test_concurrent_duplicate_requests_return_one_result(self):
        messages = []
        for _ in range(12):
            message = copy.deepcopy(self.message)
            message['request_id'] = str(uuid.uuid4())
            messages.append(message)
        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(self.send, messages))
        self.assertTrue(all(r['outcome'] == 'accepted' for r in responses))
        self.assertTrue(all(r['result'] == responses[0]['result'] for r in responses))
        self.assertEqual(self.server.inspect()['mutation_count'], 1)

    def test_gateway_validates_entire_batch_before_producing_envelope(self):
        invalid = copy.deepcopy(self.message)
        invalid['role'] = 'technician'
        for batch in ([], [request.encode(self.message)]*65,
                      [request.encode(self.message), json.dumps(invalid)]):
            with self.assertRaises(ProtocolError):
                prepare_batch(batch)
        content, pin = prepare_batch([request.encode(self.message)])
        self.assertEqual(len(pin), 64)
        entry = json.loads(content)['entries'][0]
        self.assertEqual(entry['request'], self.message)
        self.assertEqual(entry['semantic_hash'], request.semantic_hash(self.message))


if __name__ == '__main__':
    unittest.main(verbosity=2)
