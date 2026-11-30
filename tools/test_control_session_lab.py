"""Readonly session state/field boundary tests; no pipe or OBS is opened."""
import copy
import json
import unittest
import uuid

from command_result_codec import ProtocolError
from control_session_lab import SCHEMA, RecordedObservation, ReadonlySession, encode, validate_reply
from test_command_result_codec import sample


class SessionTests(unittest.TestCase):
    def setUp(self):
        value = sample(dict(operation='query', request_status='handled', outcome='committed',
            execution_status='accepted', persistence_status='confirmed', scope='process_restart_readback',
            result_revision=3, observed_revision=3, write_gate='blocked'))
        self.provider = RecordedObservation(value)
        self.instance = str(uuid.uuid4())
        self.session = ReadonlySession(self.provider, server_instance_id=self.instance)
        self.binding = copy.deepcopy(value['observed']['verified_binding'])

    def message(self, operation, **extra):
        value = dict(schema=SCHEMA, operation=operation, request_id=str(uuid.uuid4()))
        if operation != 'hello':
            value.update(session_id=self.session.session_id, server_instance_id=self.instance)
        value.update(extra)
        return value

    def send(self, message):
        return json.loads(self.session.handle(encode(message)))

    def bind(self):
        self.send(self.message('hello', versions=[1]))
        return self.send(self.message('bind', requested_binding=self.binding))

    def test_hello_bind_observe_remains_readonly_and_preserves_recorded_id(self):
        before = copy.deepcopy(self.provider.snapshot)
        self.assertEqual(self.bind()['status'], 'readonly_bound')
        result = self.send(self.message('observe', binding_epoch=self.session.epoch))
        self.assertEqual(result['status'], 'observation')
        self.assertEqual(result['payload']['observation'], before)
        self.assertEqual(result['write_gate'], 'blocked')
        self.assertEqual(self.provider.snapshot, before)

    def test_unknown_version_and_boolean_version_close(self):
        for versions in ([2], [True], [], [1, 1]):
            with self.assertRaises(ProtocolError):
                ReadonlySession(self.provider, server_instance_id=self.instance).handle(encode(self.message('hello', versions=versions)))

    def test_query_before_negotiation_or_binding_close(self):
        for negotiated in (False, True):
            session = ReadonlySession(self.provider, server_instance_id=self.instance)
            if negotiated:
                session.handle(encode(self.message('hello', versions=[1])))
            with self.assertRaises(ProtocolError):
                session.handle(encode(dict(self.message('observe', binding_epoch=str(uuid.uuid4())), session_id=session.session_id)))
            self.assertEqual(session.state, 'closed')

    def test_unknown_authority_fields_and_writes_close_without_provider_reads(self):
        for changed in (self.message('submit'), self.message('hello', versions=[1], role='technician'),
                        self.message('hello', versions=[1], session_can_write=True)):
            session = ReadonlySession(self.provider, server_instance_id=self.instance)
            with self.assertRaises(ProtocolError):
                session.handle(encode(changed))
        self.assertEqual(self.provider.reads, 0)

    def test_every_foreign_binding_rejected_without_payload(self):
        self.bind()
        for key in self.binding:
            foreign = dict(self.binding, **{key: str(uuid.uuid4())})
            result = self.send(self.message('bind', requested_binding=foreign))
            self.assertEqual(result['status'], 'rejected')
            self.assertIsNone(result['payload'])
            self.assertIsNone(self.session.epoch)

    def test_new_session_and_old_server_or_binding_tokens_never_resume(self):
        self.bind()
        old_session, old_epoch = self.session.session_id, self.session.epoch
        self.session.close()
        self.session = ReadonlySession(self.provider, server_instance_id=self.instance)
        self.send(self.message('hello', versions=[1]))
        self.assertNotEqual(self.session.session_id, old_session)
        with self.assertRaises(ProtocolError):
            self.send(dict(self.message('observe', binding_epoch=old_epoch), session_id=old_session))
        for field in ('server_instance_id', 'binding_epoch'):
            self.session = ReadonlySession(self.provider, server_instance_id=self.instance)
            self.bind()
            with self.assertRaises(ProtocolError):
                self.send(dict(self.message('observe', binding_epoch=self.session.epoch), **{field: str(uuid.uuid4())}))

    def test_request_id_reuse_closes(self):
        hello = self.message('hello', versions=[1])
        self.send(hello)
        with self.assertRaises(ProtocolError):
            self.send(dict(self.message('bind', requested_binding=self.binding), request_id=hello['request_id']))

    def test_input_change_invalidates_binding(self):
        self.bind()
        old_epoch = self.session.epoch
        self.provider.snapshot['input_semantics_hash'] = 'e'*64
        result = self.send(self.message('observe', binding_epoch=old_epoch))
        self.assertEqual(result['reason'], 'binding_or_input_changed')
        self.assertIsNone(result['payload'])
        self.assertIsNone(self.session.bound)

    def test_target_change_invalidates_binding(self):
        self.bind()
        self.provider.snapshot['verified_binding']['filter_instance_id'] = str(uuid.uuid4())
        result = self.send(self.message('observe', binding_epoch=self.session.epoch))
        self.assertEqual(result['status'], 'rejected')
        self.assertIsNone(result['binding_epoch'])

    def test_no_observation_never_substitutes_cached_state(self):
        self.bind()
        old_epoch = self.session.epoch
        self.provider.snapshot = None
        result = self.send(self.message('observe', binding_epoch=old_epoch))
        self.assertEqual(result['reason'], 'observation_unavailable')
        self.assertIsNone(result['payload'])

    def test_bad_frames_close(self):
        for raw in (b'{"schema":1,"schema":2}', b'\xff', b'null', b'x'*65537, b'{}{}', b'', b'{"schema":NaN}', b'{"schema":'):
            session = ReadonlySession(self.provider, server_instance_id=self.instance)
            with self.assertRaises(ProtocolError):
                session.handle(raw)
            self.assertEqual(session.state, 'closed')

    def test_session_message_budget_closes_instead_of_evicting_old_ids(self):
        self.bind()
        for _ in range(126):
            self.send(self.message('observe', binding_epoch=self.session.epoch))
        with self.assertRaises(ProtocolError):
            self.send(self.message('observe', binding_epoch=self.session.epoch))
        self.assertEqual(self.session.state, 'closed')

    def test_client_rejects_wrong_correlation_schema_capabilities_and_ready(self):
        hello = self.message('hello', versions=[1])
        good = self.send(hello)
        kwargs = dict(request_id=hello['request_id'], operation='hello')
        self.assertEqual(validate_reply(encode(good), **kwargs), good)
        for key, value in [('schema', 'unknown'), ('write_gate', 'ready'), ('request_id', str(uuid.uuid4())),
                           ('status', 'observation'), ('binding_epoch', str(uuid.uuid4())),
                           ('payload', dict(version=True, allowed_operations=['bind', 'observe'], observation_kind='recorded_test_observation'))]:
            with self.assertRaises(ProtocolError):
                validate_reply(encode(dict(good, **{key: value})), **kwargs)

    def test_client_checks_bound_target_and_input_on_observation(self):
        self.bind()
        command = self.message('observe', binding_epoch=self.session.epoch)
        value = self.send(command)
        kwargs = dict(request_id=command['request_id'], operation='observe', session_id=self.session.session_id,
                      server_instance_id=self.instance, binding_epoch=self.session.epoch,
                      expected_binding=self.binding, expected_input_hash=self.session.input_hash)
        self.assertEqual(validate_reply(encode(value), **kwargs), value)
        changed = copy.deepcopy(value)
        changed['payload']['observation']['verified_binding']['filter_instance_id'] = str(uuid.uuid4())
        with self.assertRaises(ProtocolError):
            validate_reply(encode(changed), **kwargs)
        changed = copy.deepcopy(value)
        changed['payload']['observation']['input_semantics_hash'] = 'a'*64
        with self.assertRaises(ProtocolError):
            validate_reply(encode(changed), **kwargs)

    def test_observation_source_requires_explicit_client_expectation(self):
        hello = self.message('hello', versions=[1])
        recorded = self.send(hello)
        with self.assertRaises(ProtocolError):
            validate_reply(encode(recorded), request_id=hello['request_id'], operation='hello', expected_kind='live_obs_settings_observation')
        self.provider.kind = 'live_obs_settings_observation'  # Synthetic provider for envelope policy only.
        session = ReadonlySession(self.provider, server_instance_id=self.instance)
        live = json.loads(session.handle(encode(hello)))
        with self.assertRaises(ProtocolError):
            validate_reply(encode(live), request_id=hello['request_id'], operation='hello')
        self.assertEqual(validate_reply(encode(live), request_id=hello['request_id'], operation='hello',
                         expected_kind='live_obs_settings_observation')['payload']['observation_kind'], 'live_obs_settings_observation')


if __name__ == '__main__':
    unittest.main(verbosity=2)
