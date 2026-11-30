"""Resource authorization boundary tests, with temporary scratch files only."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
import uuid

import command_request_codec as request
from command_result_codec import ProtocolError
from restore_resource_registry import RestoreResourceRegistry, checkpoint


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/'owned'
        self.binding = {key: str(uuid.uuid4()) for key in
                        ('installation_id', 'obs_context_id', 'obs_source_uuid', 'filter_instance_id')}
        self.registry = RestoreResourceRegistry(self.root, expected_binding=self.binding)
        self.target_path, self.protect_path = self.root/'target.json', self.root/'protect.json'
        self.target_path.write_text(json.dumps(checkpoint(self.binding, 3, 7, 0)))
        self.protect_path.write_text(json.dumps(checkpoint(self.binding, 33, 44, 2)))
        target = self.registry.register(self.target_path, kind='target')
        protect = self.registry.register(self.protect_path, kind='protection')
        self.message = dict(schema=request.SCHEMA, operation='submit', request_id=str(uuid.uuid4()),
                            command_id='restore1', requested_binding=self.binding,
                            input_semantics_hash=hashlib.sha256(b'scratch-input-v0').hexdigest(),
                            compatibility=copy.deepcopy(request.COMPATIBILITY), expected_revision=2,
                            action='restore_scratch', payload=dict(target_resource_id=target['resource_id'],
                            target_sha256=target['sha256'], protection_resource_id=protect['resource_id'],
                            protection_sha256=protect['sha256']))

    def test_paths_only_exist_in_trusted_envelope_and_digest_covers_resources(self):
        raw = request.encode(self.message)
        self.assertNotIn(str(self.root), raw)
        content, pin = self.registry.prepare([raw])
        self.assertEqual(hashlib.sha256(content).hexdigest(), pin)
        entry = json.loads(content)['entries'][0]
        self.assertEqual(entry['semantic_hash'], request.semantic_hash(self.message))
        self.assertEqual(Path(entry['resources']['target']['path']), self.target_path)
        changed = copy.deepcopy(self.message)
        changed['payload']['target_sha256'] = 'a'*64
        self.assertNotEqual(request.semantic_hash(changed), request.semantic_hash(self.message))

    def test_unknown_wrong_kind_changed_hash_and_alias_are_rejected(self):
        for key, value in [('target_resource_id', str(uuid.uuid4())), ('target_sha256', 'a'*64),
                           ('target_resource_id', self.message['payload']['protection_resource_id'])]:
            message = copy.deepcopy(self.message)
            message['payload'][key] = value
            with self.assertRaises(ProtocolError):
                self.registry.prepare([request.encode(message)])
        with self.assertRaises(ProtocolError):
            self.registry.register(self.target_path, kind='protection')

    def test_changed_or_missing_registered_files_are_not_repaired(self):
        self.target_path.write_text('changed')
        with self.assertRaises(ProtocolError):
            self.registry.prepare([request.encode(self.message)])
        self.assertEqual(self.target_path.read_text(), 'changed')
        self.target_path.rename(self.root/'moved.json')
        with self.assertRaises(FileNotFoundError):
            self.registry.prepare([request.encode(self.message)])
        self.assertFalse(self.target_path.exists())

    def test_outside_root_and_client_authority_fields_are_rejected(self):
        outside = self.root.parent/'outside.json'
        outside.write_bytes(self.target_path.read_bytes())
        for path in (outside, self.root/'..'/'outside.json'):
            with self.assertRaises(ProtocolError):
                self.registry.register(path, kind='target')
        for key in ('path', 'role', 'confirmed', 'working_path'):
            message = copy.deepcopy(self.message)
            message['payload'][key] = 'client-controlled'
            with self.assertRaises(ProtocolError):
                self.registry.prepare([json.dumps(message)])

    def test_foreign_binding_and_checkpoint_semantics_rejected(self):
        for field in self.binding:
            value = checkpoint(self.binding, 3, 7, 0)
            key = dict(obs_context_id='context', obs_source_uuid='source_uuid').get(field, field)
            value[key] = str(uuid.uuid4())
            path = self.root/f'{field}.json'
            path.write_text(json.dumps(value))
            with self.assertRaises(ProtocolError):
                self.registry.register(path, kind='target')
        for field, item in [('observed_revision', True), ('state_hash', 'a'*64),
                            ('params', {'a': 3.0, 'b': 7}), ('approval', 'approved'), ('input', 'HLG')]:
            value = checkpoint(self.binding, 3, 7, 0)
            value[field] = item
            path = self.root/f'invalid-{field}.json'
            path.write_text(json.dumps(value))
            with self.assertRaises(ProtocolError):
                self.registry.register(path, kind='target')

    def test_checkpoint_duplicate_keys_and_nonfinite_are_rejected(self):
        raw = json.dumps(checkpoint(self.binding, 3, 7, 0))
        for number, bad in enumerate((raw.replace('"a": 3', '"a": 3, "a": 4'),
                                      raw.replace('"a": 3', '"a": NaN'))):
            path = self.root/f'bad-{number}.json'
            path.write_text(bad)
            with self.assertRaises(ValueError):
                self.registry.register(path, kind='target')

    def test_retry_keeps_paths_and_registry_scope_is_checked(self):
        content, _ = self.registry.prepare([request.encode(self.message)])
        paths = json.loads(content)['entries'][0]['resources']
        retry = copy.deepcopy(self.message)
        retry['request_id'] = str(uuid.uuid4())
        retried, _ = self.registry.prepare([request.encode(retry)])
        self.assertEqual(json.loads(retried)['entries'][0]['resources'], paths)
        retry['requested_binding']['installation_id'] = str(uuid.uuid4())
        with self.assertRaises(ProtocolError):
            self.registry.prepare([request.encode(retry)])

    def test_hardlink_alias_and_unbacked_restore_dispatch_are_rejected(self):
        alias = self.root/'alias.json'
        os.link(self.target_path, alias)
        with self.assertRaises(ProtocolError):
            self.registry.register(alias, kind='protection')
        from isolated_command_server import IsolatedCommandServer
        server = IsolatedCommandServer(binding=self.binding,
                                       input_semantics_hash=self.message['input_semantics_hash'],
                                       initial={'a': 33, 'b': 44}, revision=2)
        response = json.loads(server.dispatch(request.encode(self.message),
                                              session_can_read=True, session_can_write=True))
        self.assertEqual(response['outcome'], 'rejected')
        self.assertEqual(server.inspect()['mutation_count'], 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
