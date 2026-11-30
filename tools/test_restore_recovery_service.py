"""Synthetic proof boundary tests; actual OBS runs are recorded separately."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import uuid

import command_request_codec as request
from command_result_codec import ProtocolError
from restore_recovery_service import RestoreRecoveryService, canonical, make_ticket
from restore_resource_registry import RestoreResourceRegistry, checkpoint, checkpoint_state_hash


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        binding = {key: str(uuid.uuid4()) for key in
                   ('installation_id', 'obs_context_id', 'obs_source_uuid', 'filter_instance_id')}
        registry = RestoreResourceRegistry(self.root, expected_binding=binding)
        target, protect = self.root/'target.json', self.root/'protect.json'
        target.write_bytes(canonical(checkpoint(binding, 3, 7, 0)))
        protect.write_bytes(canonical(checkpoint(binding, 33, 44, 2)))
        tr, pr = registry.register(target, kind='target'), registry.register(protect, kind='protection')
        self.original = dict(schema=request.SCHEMA, operation='submit', request_id=str(uuid.uuid4()), command_id='r1',
                requested_binding=binding, input_semantics_hash=hashlib.sha256(b'scratch-input-v0').hexdigest(),
                compatibility=copy.deepcopy(request.COMPATIBILITY), expected_revision=2, action='restore_scratch',
                payload=dict(target_resource_id=tr['resource_id'], target_sha256=tr['sha256'],
                             protection_resource_id=pr['resource_id'], protection_sha256=pr['sha256']))
        batch, _ = registry.prepare([request.encode(self.original)])
        self.resources = json.loads(batch)['entries'][0]['resources']
        fingerprint = request.semantic_hash(self.original)
        Path(self.resources['intent_path']).write_bytes(canonical(dict(schema='scratch-restore-intent-v0',
                context=binding['obs_context_id'], source_uuid=binding['obs_source_uuid'],
                installation_id=binding['installation_id'], filter_instance_id=binding['filter_instance_id'],
                command_id='r1', request_hash=fingerprint, base_revision=2, target_sha256=tr['sha256'], protection_sha256=pr['sha256'])))
        Path(self.resources['working_path']).write_bytes(canonical(checkpoint(binding, 3, 7, 3)))
        state_hash = checkpoint_state_hash(dict(a=3, b=7))
        product = dict(schema='scratch-product-v0', algorithm='no-render-v0', input='scratch-input-v0',
                       a=3, b=7, revision=3, state_hash=state_hash,
                       receipts=dict(r1=dict(request_hash=fingerprint, result_revision=3, result_hash=state_hash)))
        self.scene_path = self.root/'scene.json'
        self.scene_path.write_bytes(canonical(dict(modules=dict(yx_p4_context=dict(obs_context_id=binding['obs_context_id'])),
                sources=[dict(uuid=binding['obs_source_uuid'], filters=[dict(id='p4-identity-filter',
                settings=dict(p4_filter_instance_id=binding['filter_instance_id'], yx_p4_product=product))])])))
        raw, pin = make_ticket(self.original, self.resources, root=self.root, scene_file=self.scene_path)
        self.ticket_path = self.root/'ticket.json'
        self.ticket_path.write_bytes(raw)
        self.service = RestoreRecoveryService(self.ticket_path, ticket_pin=pin)
        self.query = dict(schema=request.SCHEMA, operation='query', request_id=str(uuid.uuid4()), command_id='r1',
                          requested_binding=binding, expected_request_hash=fingerprint)
        self.response = dict(schema='yx-color-workbench.command-result.v0-draft', operation='query',
                request_id=self.query['request_id'], command_id='r1', requested_binding=binding,
                request_status='handled', outcome='accepted', execution_status='accepted', persistence_status='pending',
                persistence_scope='none', reason='awaiting_save_confirmation', request_hash=fingerprint,
                result=dict(revision=3, state_hash=state_hash), observed=dict(verified_binding=binding,
                revision=3, state_hash=state_hash, input_semantics_hash=self.original['input_semantics_hash'],
                observation_id=str(uuid.uuid4())), write_gate='blocked')

    def inspect(self, restart=True):
        return json.loads(self.service.inspect(json.dumps(self.response), query=self.query, restart_verified=restart))

    def confirm(self):
        return json.loads(self.service.confirm(json.dumps(self.response), query=self.query,
                                              restart_verified=True, session_can_confirm=True))

    def hashes(self):
        return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.rglob('*') if p.is_file()}

    def test_query_is_read_only_and_missing_record_is_not_committed(self):
        before = self.hashes()
        result = self.inspect()
        self.assertEqual((result['outcome'], result['execution_status'], result['reason']),
                         ('unknown', 'accepted', 'saved_state_without_completion_record'))
        self.assertEqual(before, self.hashes())

    def test_explicit_confirmation_then_read_only_committed(self):
        self.assertEqual(self.confirm()['outcome'], 'committed')
        before = self.hashes()
        self.assertEqual(self.inspect()['persistence_scope'], 'process_restart_readback')
        self.assertEqual(before, self.hashes())
        self.assertEqual(self.confirm()['write_gate'], 'blocked')
        self.assertEqual(before, self.hashes())

    def test_confirmation_needs_trusted_permission_and_restart(self):
        for flags in (dict(), dict(session_can_confirm=True), dict(restart_verified=True),
                      dict(session_can_confirm='true', restart_verified=True)):
            with self.assertRaises(ProtocolError):
                self.service.confirm(json.dumps(self.response), query=self.query, **flags)
        self.assertEqual(self.inspect(restart=False)['outcome'], 'unknown')
        self.assertFalse((self.root/'completion.json').exists())

    def test_missing_and_changed_ticket_never_reconstruct(self):
        self.ticket_path.write_bytes(self.ticket_path.read_bytes()+b' ')
        self.assertEqual(self.inspect()['outcome'], 'unknown')
        self.ticket_path.rename(self.root/'lost-ticket.json')
        before = self.hashes()
        self.assertEqual(self.inspect()['outcome'], 'unknown')
        self.assertEqual(before, self.hashes())

    def test_each_required_evidence_loss_revokes_completion(self):
        self.confirm()
        for path in (self.resources['target']['path'], self.resources['protection']['path'],
                     self.resources['intent_path'], self.resources['working_path']):
            file = Path(path)
            raw = file.read_bytes()
            file.rename(file.with_suffix('.missing'))
            before = self.hashes()
            self.assertEqual(self.inspect()['outcome'], 'unknown')
            self.assertEqual(before, self.hashes())
            file.with_suffix('.missing').rename(file)
            file.write_bytes(raw+b' ')
            self.assertEqual(self.inspect()['outcome'], 'unknown')
            file.write_bytes(raw)

    def test_changed_completion_not_overwritten(self):
        self.confirm()
        path = self.root/'completion.json'
        path.write_bytes(b'{}')
        self.assertEqual(self.inspect()['reason'], 'invalid_completion_evidence')
        with self.assertRaises(ProtocolError):
            self.confirm()
        self.assertEqual(path.read_bytes(), b'{}')

    def test_disk_live_divergence_and_duplicate_filter_fail_closed(self):
        self.confirm()
        original = self.scene_path.read_bytes()
        value = json.loads(original)
        value['sources'][0]['filters'].append(copy.deepcopy(value['sources'][0]['filters'][0]))
        self.scene_path.write_bytes(canonical(value))
        self.assertEqual(self.inspect()['outcome'], 'unknown')
        value = json.loads(original)
        value['sources'][0]['filters'][0]['settings']['yx_p4_product']['revision'] = 4
        self.scene_path.write_bytes(canonical(value))
        self.assertEqual(self.inspect()['outcome'], 'unknown')

    def test_missing_receipt_does_not_infer_rejection_or_replay(self):
        self.response.update(outcome='unknown', execution_status='unknown', persistence_status='unknown',
                             reason='no_durable_execution_evidence', result=None, request_hash=None)
        before = self.hashes()
        result = self.inspect()
        self.assertEqual(result['execution_status'], 'unknown')
        self.assertIsNone(result['result'])
        self.assertEqual(before, self.hashes())
        with self.assertRaises(ProtocolError):
            self.confirm()

    def test_wrong_correlation_and_schema_raise_before_evidence_use(self):
        before = self.hashes()
        for field, value in [('request_id', str(uuid.uuid4())), ('schema', 'future'), ('request_hash', 'a'*64)]:
            changed = dict(self.response, **{field: value})
            with self.assertRaises(ProtocolError):
                self.service.inspect(json.dumps(changed), query=self.query, restart_verified=True)
        self.assertEqual(before, self.hashes())

    def test_foreign_query_rejection_does_not_read_or_disclose_ticket(self):
        foreign = copy.deepcopy(self.query)
        foreign['requested_binding']['filter_instance_id'] = str(uuid.uuid4())
        rejected = copy.deepcopy(self.response)
        rejected.update(requested_binding=foreign['requested_binding'], request_status='rejected',
                        outcome='unknown', execution_status='unknown', persistence_status='unknown',
                        reason='identity_mismatch', request_hash=None, result=None, observed=None)
        # Invalid ticket bytes must be irrelevant to a rejected foreign query.
        self.ticket_path.write_bytes(b'not JSON')
        before = self.hashes()
        result = json.loads(self.service.inspect(json.dumps(rejected), query=foreign, restart_verified=True))
        self.assertTrue(all(result[k] is None for k in ('request_hash', 'result', 'observed')))
        self.assertEqual(before, self.hashes())

    def test_historical_receipt_with_newer_observation_is_not_confirmed(self):
        self.confirm()
        self.response['observed'].update(revision=4, state_hash='b'*64)
        self.assertEqual(self.inspect()['outcome'], 'unknown')
        self.assertEqual(self.inspect()['result']['revision'], 3)
        self.assertEqual(self.inspect()['observed']['revision'], 4)

    def test_writer_failure_preserves_known_execution_without_publishing(self):
        for point in ('before_open', 'prefix_written', 'record_closed'):
            def fail(stage):
                if stage == point:
                    raise OSError('simulated write failure')
            result = json.loads(self.service.confirm(json.dumps(self.response), query=self.query,
                                restart_verified=True, session_can_confirm=True, fault=fail))
            self.assertEqual((result['outcome'], result['execution_status'], result['persistence_status']),
                             ('unknown', 'accepted', 'unknown'))
            self.assertEqual(result['result']['revision'], 3)
            self.assertFalse((self.root/'completion.json').exists())
            self.assertEqual(self.inspect()['outcome'], 'unknown')

    def test_real_filesystem_record_path_conflict_returns_unknown(self):
        (self.root/'completion.json').mkdir()
        result = self.confirm()
        self.assertEqual(result['reason'], 'completion_record_unavailable')
        self.assertEqual((result['outcome'], result['execution_status']), ('unknown', 'accepted'))
        self.assertEqual(self.inspect()['outcome'], 'unknown')

    def test_completed_response_loss_is_resolved_by_query_without_confirmation(self):
        class LostResponse(Exception):
            pass
        def lose(stage):
            if stage == 'before_response':
                raise LostResponse()
        with self.assertRaises(LostResponse):
            self.service.confirm(json.dumps(self.response), query=self.query, restart_verified=True,
                                 session_can_confirm=True, fault=lose)
        before = self.hashes()
        recreated = RestoreRecoveryService(self.ticket_path, ticket_pin=self.service.ticket_pin)
        result = json.loads(recreated.inspect(json.dumps(self.response), query=self.query, restart_verified=True))
        self.assertEqual((result['outcome'], result['write_gate']), ('committed', 'blocked'))
        self.assertEqual(before, self.hashes())

    def test_complete_temp_file_does_not_count_as_published_record(self):
        class Stopped(Exception):
            pass
        def stop(stage):
            if stage == 'record_closed':
                raise Stopped()
        with self.assertRaises(Stopped):
            self.service.confirm(json.dumps(self.response), query=self.query, restart_verified=True,
                                 session_can_confirm=True, fault=stop)
        self.assertEqual(len(list(self.root.glob('completion.*.tmp'))), 1)
        self.assertFalse((self.root/'completion.json').exists())
        self.assertEqual(self.inspect()['outcome'], 'unknown')


if __name__ == '__main__':
    unittest.main(verbosity=2)
