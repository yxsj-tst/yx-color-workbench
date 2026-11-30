"""Windows DPAPI and protected-catalog failure boundaries, temporary files only."""
import copy
import json
import os
from pathlib import Path
import unittest
import uuid

from command_result_codec import ProtocolError
from protected_restore_catalog import ProtectedRestoreCatalog, dpapi
from restore_recovery_service import canonical, make_ticket
import test_restore_recovery_service as recovery_fixture


@unittest.skipUnless(os.name == 'nt', 'Windows DPAPI test')
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.fixture = recovery_fixture.RecoveryTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.installation = self.fixture.original['requested_binding']['installation_id']
        self.catalog = ProtectedRestoreCatalog(self.root, installation_id=self.installation)

    def bootstrap(self):
        self.catalog.bootstrap(session_can_register=True)

    def enroll(self):
        return self.catalog.enroll(self.fixture.ticket_path, ticket_pin=self.fixture.service.ticket_pin,
                                   session_can_register=True)

    def test_missing_catalog_does_not_bootstrap_or_scan(self):
        before = self.fixture.hashes()
        with self.assertRaises(FileNotFoundError):
            self.catalog.load()
        with self.assertRaises(ProtocolError):
            self.catalog.bootstrap()
        self.assertEqual(before, self.fixture.hashes())

    def test_recreated_catalog_loads_and_resolves_without_external_ticket_pin(self):
        self.bootstrap()
        ticket_id = self.enroll()
        before = self.fixture.hashes()
        reopened = ProtectedRestoreCatalog(self.root, installation_id=self.installation)
        service = reopened.resolve(ticket_id)
        result = json.loads(service.inspect(json.dumps(self.fixture.response), query=self.fixture.query, restart_verified=True))
        self.assertEqual(result['outcome'], 'unknown')  # No completion record created by load.
        self.assertEqual(result['execution_status'], 'accepted')
        self.assertEqual(before, self.fixture.hashes())
        self.assertNotIn(self.fixture.service.ticket_pin.encode(), self.catalog.path.read_bytes())

    def test_reenrollment_idempotence_and_conflict_preserve_catalog(self):
        self.bootstrap()
        ticket_id = self.enroll()
        before = self.catalog.path.read_bytes()
        self.assertEqual(self.enroll(), ticket_id)
        clone = self.root/'clone-ticket.json'
        clone.write_bytes(self.fixture.ticket_path.read_bytes())
        with self.assertRaises(ProtocolError):
            self.catalog.enroll(clone, ticket_pin=self.fixture.service.ticket_pin, session_can_register=True)
        self.assertEqual(self.catalog.path.read_bytes(), before)
        with self.assertRaises(ProtocolError):
            self.catalog.bootstrap(session_can_register=True)

    def test_corruption_and_plaintext_never_fall_back(self):
        self.bootstrap()
        self.enroll()
        protected = self.catalog.path.read_bytes()
        changed = bytearray(protected)
        changed[len(changed)//2] ^= 1
        for raw in (bytes(changed), b'{}', b'', protected[:20]):
            self.catalog.path.write_bytes(raw)
            before = self.fixture.hashes()
            with self.assertRaises((OSError, ValueError)):
                self.catalog.load()
            self.assertEqual(before, self.fixture.hashes())

    def test_installation_and_root_purpose_mismatch_rejected(self):
        self.bootstrap()
        other = ProtectedRestoreCatalog(self.root, installation_id=str(uuid.uuid4()))
        with self.assertRaises(OSError):
            other.load()
        copied_root = self.root/'copied'
        copied_root.mkdir()
        copied = ProtectedRestoreCatalog(copied_root, installation_id=self.installation)
        copied.path.write_bytes(self.catalog.path.read_bytes())
        with self.assertRaises(OSError):
            copied.load()

    def test_unknown_or_changed_ticket_never_adopted(self):
        self.bootstrap()
        ticket_id = self.enroll()
        with self.assertRaises(ProtocolError):
            self.catalog.resolve(str(uuid.uuid4()))
        self.fixture.ticket_path.write_bytes(self.fixture.ticket_path.read_bytes()+b' ')
        with self.assertRaises(ProtocolError):
            self.catalog.resolve(ticket_id)
        self.assertEqual(len(self.catalog.load()['entries']), 1)

    def test_interruption_before_replace_preserves_previous_catalog(self):
        self.bootstrap()
        self.enroll()
        before = self.catalog.path.read_bytes()
        original = copy.deepcopy(self.fixture.original)
        original['command_id'] = 'r2'
        raw, pin = make_ticket(original, self.fixture.resources, root=self.root, scene_file=self.fixture.scene_path)
        second = self.root/'second-ticket.json'
        second.write_bytes(raw)
        def stop(stage):
            raise RuntimeError(stage)
        with self.assertRaises(RuntimeError):
            self.catalog.enroll(second, ticket_pin=pin, session_can_register=True, fault=stop)
        self.assertEqual(self.catalog.path.read_bytes(), before)
        self.assertEqual(len(self.catalog.load()['entries']), 1)
        self.assertEqual(len(list(self.root.glob('catalog.*.tmp'))), 1)

    def test_authenticated_but_invalid_catalog_schema_still_rejected(self):
        self.bootstrap()
        value = self.catalog.load()
        for field, bad in [('schema', 'future'), ('generation', True), ('root', 'other')]:
            changed = dict(value, **{field: bad})
            self.catalog.path.write_bytes(dpapi(canonical(changed), self.catalog.entropy))
            with self.assertRaises(ProtocolError):
                self.catalog.load()

    def test_valid_old_catalog_replay_is_not_rollback_protected(self):
        self.bootstrap()
        ticket_id = self.enroll()
        old = self.catalog.path.read_bytes()
        original = copy.deepcopy(self.fixture.original)
        original['command_id'] = 'r2'
        raw, pin = make_ticket(original, self.fixture.resources, root=self.root, scene_file=self.fixture.scene_path)
        second = self.root/'second-ticket.json'
        second.write_bytes(raw)
        self.catalog.enroll(second, ticket_pin=pin, session_can_register=True)
        self.assertEqual(self.catalog.load()['generation'], 2)
        self.catalog.path.write_bytes(old)
        self.assertEqual(self.catalog.load()['generation'], 1)  # Known measured limitation.
        service = self.catalog.resolve(ticket_id)
        result = json.loads(service.inspect(json.dumps(self.fixture.response), query=self.fixture.query, restart_verified=True))
        self.assertEqual(result['write_gate'], 'blocked')


if __name__ == '__main__':
    unittest.main(verbosity=2)
