"""Trusted, process-local lab resource catalog. Client requests never choose paths.

Owned files are content-verified on registration and batch preparation. Actual
OBS rechecks them before restore. No automatic repair or production ACL claims.
"""
import copy
import hashlib
import json
from pathlib import Path
import stat
import uuid

import command_request_codec as request
from command_result_codec import (_pairs, binding, digest, fields, identifier,
                                  require, revision, MAX_BYTES)
from obs_request_adapter import prepare_batch


def checkpoint_state_hash(params):
    return hashlib.sha256((f'schema=scratch-product-v0;algorithm=no-render-v0;'
                           f'input=scratch-input-v0;a={params["a"]};b={params["b"]}').encode()).hexdigest()


def checkpoint(binding, a, b, revision):
    """Build a lab checkpoint from trusted fixture state, never client payload."""
    return dict(schema='scratch-product-checkpoint-v0', approval='not_approved',
                context=binding['obs_context_id'], source_uuid=binding['obs_source_uuid'],
                installation_id=binding['installation_id'], filter_instance_id=binding['filter_instance_id'],
                algorithm='no-render-v0', input='scratch-input-v0', parameter_schema='scratch-product-v0',
                observed_revision=revision, params=dict(a=a, b=b), state_hash=checkpoint_state_hash(dict(a=a, b=b)))


def validate_checkpoint(value, expected_binding):
    fields(value, {'schema', 'approval', 'context', 'source_uuid', 'installation_id',
                   'filter_instance_id', 'algorithm', 'input', 'parameter_schema',
                   'observed_revision', 'state_hash', 'params'})
    require(value['schema'] == 'scratch-product-checkpoint-v0' and
            value['approval'] == 'not_approved' and value['algorithm'] == 'no-render-v0' and
            value['input'] == 'scratch-input-v0' and value['parameter_schema'] == 'scratch-product-v0',
            'unsupported checkpoint semantics')
    actual = dict(installation_id=value['installation_id'], obs_context_id=value['context'],
                  obs_source_uuid=value['source_uuid'], filter_instance_id=value['filter_instance_id'])
    binding(actual)
    require(actual == expected_binding, 'checkpoint belongs to another binding')
    revision(value['observed_revision'])
    fields(value['params'], {'a', 'b'})
    for item in value['params'].values():
        require(type(item) is int and 0 <= item <= 100, 'invalid checkpoint parameter')
    digest(value['state_hash'])
    require(value['state_hash'] == checkpoint_state_hash(value['params']), 'checkpoint state hash mismatch')


def safe_path(root, path):
    root, path = Path(root).absolute(), Path(path).absolute()
    require(path.is_relative_to(root), 'resource path outside owned root')
    # Reject symlinks and Windows junction/reparse components, including root's
    # parents, before resolving. This is lab validation, not a hostile-OS sandbox.
    for component in (*reversed(path.parents), path):
        if component.exists() or component.is_symlink():
            info = component.lstat()
            require(not stat.S_ISLNK(info.st_mode) and
                    not getattr(info, 'st_file_attributes', 0) & 0x400, 'reparse resource path')
    require(path.resolve().is_relative_to(root.resolve()), 'resolved path outside owned root')
    return path


class RestoreResourceRegistry:
    def __init__(self, root, *, expected_binding):
        binding(expected_binding)
        self.root = Path(root).absolute()
        safe_path(self.root, self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.binding = copy.deepcopy(expected_binding)
        self._resources = {}

    def register(self, path, *, kind):
        require(kind in ('target', 'protection'), 'invalid resource kind')
        path = safe_path(self.root, path)
        raw = path.read_bytes()
        require(len(raw) <= MAX_BYTES, 'checkpoint too large')
        def constant(_):
            raise ValueError('non-finite checkpoint')
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=constant)
        validate_checkpoint(value, self.binding)
        require(all(not path.samefile(item['path']) for item in self._resources.values()),
                'resource file alias already registered')
        resource_id = str(uuid.uuid4())
        self._resources[resource_id] = dict(path=str(path), kind=kind,
                                           sha256=hashlib.sha256(raw).hexdigest())
        return dict(resource_id=resource_id, sha256=self._resources[resource_id]['sha256'])

    def resolve(self, resource_id, expected_hash, *, kind):
        identifier(resource_id)
        digest(expected_hash)
        entry = self._resources.get(resource_id)
        require(entry is not None and entry['kind'] == kind, 'resource missing or wrong kind')
        path = safe_path(self.root, entry['path'])
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == entry['sha256'] == expected_hash, 'resource changed')
        return copy.deepcopy(entry)

    def prepare(self, raw_requests):
        content, _ = prepare_batch(raw_requests)  # Parse entire batch first.
        batch = json.loads(content)
        for entry in batch['entries']:
            message = entry['request']
            if message['operation'] == 'query':
                continue
            require(message['action'] == 'restore_scratch', 'restore gateway only')
            require(message['requested_binding'] == self.binding, 'wrong resource scope')
            payload = message['payload']
            resources = {kind: self.resolve(payload[f'{kind}_resource_id'], payload[f'{kind}_sha256'], kind=kind)
                         for kind in ('target', 'protection')}
            require(not Path(resources['target']['path']).samefile(resources['protection']['path']), 'aliased resources')
            key = hashlib.sha256((json.dumps(self.binding, sort_keys=True) + '\n' + message['command_id']).encode()).hexdigest()
            operation = safe_path(self.root, self.root/'operations'/key)
            operation.mkdir(parents=True, exist_ok=True)
            resources['intent_path'] = str(safe_path(self.root, operation/'intent.json'))
            resources['working_path'] = str(safe_path(self.root, operation/'working.json'))
            entry['resources'] = resources
        content = json.dumps(batch, sort_keys=True, separators=(',', ':')).encode('utf-8')
        return content, hashlib.sha256(content).hexdigest()
