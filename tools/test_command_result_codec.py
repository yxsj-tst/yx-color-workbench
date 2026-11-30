"""Boundary and client fail-closed checks; no OBS process is started."""
import copy
import json
from pathlib import Path
import unittest
import uuid
from command_result_codec import SCHEMA,BINDING,FIELDS,ProtocolError,RecoveryResultGate,decode,encode


def sample(example):
    binding={key:str(uuid.uuid5(uuid.NAMESPACE_URL,'p4-codec-test/'+key)) for key in BINDING}
    revision=example['result_revision']
    observed=example['observed_revision']
    return dict(schema=SCHEMA,operation=example['operation'],request_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'p4-request')),
        command_id='restore1',requested_binding=binding,request_status=example['request_status'],outcome=example['outcome'],
        execution_status=example['execution_status'],persistence_status=example['persistence_status'],
        persistence_scope=example['scope'],reason='identity_mismatch' if example['request_status']=='rejected' and example['operation']=='query' else
        'verified_pre_mutation_rejection' if example['outcome']=='rejected' else 'completion_verified' if example['outcome']=='committed' else
        'awaiting_save_confirmation' if example['outcome']=='accepted' else 'evidence_incomplete_or_divergent',
        request_hash='a'*64 if revision is not None else None,
        result=dict(revision=revision,state_hash='b'*64) if revision is not None else None,
        observed=dict(verified_binding=copy.deepcopy(binding),revision=observed,state_hash='b'*64 if observed==revision else 'c'*64,
            input_semantics_hash='d'*64,observation_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'p4-observation'))) if observed is not None else None,
        write_gate='blocked')


class CodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model=json.loads((Path(__file__).resolve().parents[1]/'review/command-result-v0-draft.json').read_text())
        assert model['response_schema']==SCHEMA and set(model['result_fields'])==FIELDS and set(model['binding_fields'])==BINDING
        cls.examples=[sample(e) for e in model['example_cases']]

    def setUp(self):self.message=copy.deepcopy(self.examples[1])

    def consume(self,gate,raw,**override):
        expected=dict(request_id=self.message['request_id'],command_id='restore1',requested_binding=self.message['requested_binding'])
        expected.update(override)
        return gate.consume(raw,**expected)

    def test_seven_examples_roundtrip(self):
        for message in self.examples:
            with self.subTest(outcome=message['outcome'],operation=message['operation']):
                before=copy.deepcopy(message)
                self.assertEqual(decode(encode(message)),message)
                self.assertEqual(message,before)

    def test_invalid_field_matrix(self):
        variants=[]
        def add(name,change):
            message=copy.deepcopy(self.message);change(message);variants.append((name,message))
        add('unknown_schema',lambda m:m.update(schema='newer-unknown'))
        add('extra_role',lambda m:m.update(role='technician'))
        add('missing_result',lambda m:m.pop('result'))
        add('extra_nested_field',lambda m:m['result'].update(path='not-authority'))
        add('boolean_revision',lambda m:m['result'].update(revision=True))
        add('float_revision',lambda m:m['result'].update(revision=3.0))
        add('negative_revision',lambda m:m['result'].update(revision=-1))
        add('revision_overflow',lambda m:m['result'].update(revision=2**63))
        add('uppercase_hash',lambda m:m['result'].update(state_hash='A'*64))
        add('short_hash',lambda m:m.update(request_hash='bad'))
        add('missing_verified_hash',lambda m:m.update(request_hash=None))
        add('invalid_binding_uuid',lambda m:m['requested_binding'].update(filter_instance_id='same-name'))
        add('extra_binding_field',lambda m:m['requested_binding'].update(source_name='not-an-id'))
        add('missing_binding_field',lambda m:m['requested_binding'].pop('installation_id'))
        add('foreign_observation',lambda m:m['observed']['verified_binding'].update(filter_instance_id=str(uuid.uuid4())))
        add('same_revision_conflicting_hash',lambda m:m['observed'].update(state_hash='e'*64))
        add('observed_revision_regression',lambda m:m['observed'].update(revision=2))
        add('ready_not_authorized_by_commit',lambda m:m.update(write_gate='ready'))
        add('committed_but_pending',lambda m:m.update(persistence_status='pending'))
        add('committed_but_unknown_execution',lambda m:m.update(execution_status='unknown'))
        add('unproven_powerloss_scope',lambda m:m.update(persistence_scope='power_loss'))
        add('invalid_reason_type',lambda m:m.update(reason=[]))
        add('unknown_reason',lambda m:m.update(reason='guess-success'))
        add('pending_reason_on_commit',lambda m:m.update(reason='awaiting_save_confirmation'))
        add('unknown_reason_on_commit',lambda m:m.update(reason='save_confirmation_unavailable'))
        add('unknown_with_confirmed_persistence',lambda m:m.update(outcome='unknown'))
        add('query_cannot_reject_original_command',lambda m:m.update(request_status='rejected',outcome='rejected',execution_status='rejected',persistence_status='not_applicable'))
        for name,message in variants:
            with self.subTest(name=name),self.assertRaises(ProtocolError):decode(json.dumps(message))
        print(f'negative_response_variants={len(variants)}')

    def test_ambiguous_or_malformed_json(self):
        raw=encode(self.message)
        invalid=[raw[:-1]+',"outcome":"committed"}',raw.replace('"revision":3','"revision":3,"revision":3',1),
            raw.replace('"revision":3','"revision":NaN',1),raw.replace('"revision":3','"revision":Infinity',1),
            raw+raw,raw[:-1],b'\xff',b' '*65537,'['*1500+'0'+']'*1500,'null']
        for body in invalid:
            with self.subTest(body_type=type(body).__name__),self.assertRaises(ProtocolError):decode(body)

    def test_fail_closed_preserves_cached_data_but_marks_stale(self):
        gate=RecoveryResultGate();self.consume(gate,encode(self.message))
        previous=copy.deepcopy((gate.result,gate.observed))
        gate.write_gate='ready'
        with self.assertRaises(ProtocolError):self.consume(gate,'{ malformed')
        self.assertEqual(gate.write_gate,'blocked');self.assertFalse(gate.observation_is_current)
        self.assertEqual((gate.result,gate.observed),previous)

    def test_transport_correlation_and_target_mismatch(self):
        overrides=[dict(request_id=str(uuid.uuid4())),dict(command_id='different'),
            dict(requested_binding={**self.message['requested_binding'],'installation_id':str(uuid.uuid4())}),
            dict(expected_request_hash='e'*64)]
        for override in overrides:
            gate=RecoveryResultGate();gate.write_gate='ready'
            with self.subTest(override=override),self.assertRaises(ProtocolError):self.consume(gate,encode(self.message),**override)
            self.assertEqual(gate.write_gate,'blocked')

    def test_historical_result_does_not_replace_current_observation(self):
        gate=RecoveryResultGate();message=self.examples[2]
        self.consume(gate,encode(message))
        self.assertEqual(gate.result['revision'],3);self.assertEqual(gate.observed['revision'],4)
        self.assertEqual(gate.write_gate,'blocked')

    def test_unknown_preserves_known_execution(self):
        message=decode(encode(self.examples[3]))
        self.assertEqual(message['outcome'],'unknown');self.assertEqual(message['execution_status'],'accepted')
        self.assertEqual(message['result']['revision'],3)

    def test_rejected_query_exposes_no_target_state(self):
        message=copy.deepcopy(self.examples[5])
        self.assertIsNone(decode(encode(message))['observed'])
        message['observed']=copy.deepcopy(self.message['observed'])
        with self.assertRaises(ProtocolError):decode(json.dumps(message))

    def test_unavailable_observation_is_null_not_cached(self):
        gate=RecoveryResultGate();self.consume(gate,encode(self.message))
        message=copy.deepcopy(self.examples[4]);message['observed']=None
        self.consume(gate,encode(message))
        self.assertIsNone(gate.observed);self.assertFalse(gate.observation_is_current)


if __name__=='__main__':unittest.main(verbosity=2)
