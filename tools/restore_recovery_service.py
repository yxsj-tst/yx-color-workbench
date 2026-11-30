"""Lab-only recovery proof over strict OBS query + pinned server resource ticket.

Queries never create/repair evidence. Completion is an explicit trusted service
action after an independently restarted OBS readback, not a client permission.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import uuid

import command_request_codec as request
import command_result_codec as response
from restore_resource_registry import safe_path, validate_checkpoint, checkpoint_state_hash


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')


def strict_json(raw):
    response.require(type(raw) is bytes and len(raw) <= 8*1024*1024, 'invalid evidence bytes')
    def constant(_):
        raise response.ProtocolError('non-finite evidence')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=response._pairs, parse_constant=constant)


def make_ticket(original, resources, *, root, scene_file):
    request.validate(original)
    response.require(original['operation'] == 'submit' and original['action'] == 'restore_scratch', 'not a restore')
    root = Path(root).absolute()
    resources = copy.deepcopy(resources)
    response.fields(resources, {'target', 'protection', 'intent_path', 'working_path'})
    for kind in ('target', 'protection'):
        response.fields(resources[kind], {'path', 'kind', 'sha256'})
        response.require(resources[kind]['kind'] == kind and
                         resources[kind]['sha256'] == original['payload'][kind+'_sha256'], 'resource mismatch')
        safe_path(root, resources[kind]['path'])
    for key in ('intent_path', 'working_path'):
        safe_path(root, resources[key])
    paths = [resources[k]['path'] for k in ('target', 'protection')] + [resources[k] for k in ('intent_path', 'working_path')]
    response.require(len({str(Path(p).resolve()).casefold() for p in paths}) == 4, 'evidence paths overlap')
    ticket = dict(schema='scratch-restore-recovery-ticket-v0', original_request=copy.deepcopy(original),
                  resources=resources, root=str(root), scene_file=str(Path(scene_file).absolute()))
    raw = canonical(ticket)
    return raw, hashlib.sha256(raw).hexdigest()


def publish_completion_record(root, path, proof, *, fault=None):
    """Shared trusted lab publisher; complete closed NTFS file, exclusive publication."""
    def stage(name):
        if fault:
            fault(name)
    if path.exists():
        response.require(strict_json(path.read_bytes()) == proof, 'conflicting completion record')
    else:
        stage('before_open')
        temporary = safe_path(root, Path(root)/f'completion.{uuid.uuid4()}.tmp')
        encoded = canonical(proof)
        with temporary.open('xb') as output:
            half = len(encoded)//2
            output.write(encoded[:half])
            output.flush()
            stage('prefix_written')
            output.write(encoded[half:])
            output.flush()
            os.fsync(output.fileno())
        response.require(strict_json(temporary.read_bytes()) == proof, 'completion self-check failed')
        stage('record_closed')
        # Same-root hard link publishes a complete closed file without
        # overwriting an existing record. Lab NTFS profile only.
        try:
            os.link(temporary, path)
        except FileExistsError:
            response.require(strict_json(path.read_bytes()) == proof, 'conflicting completion record')
        stage('published')
        safe_path(root, temporary).unlink()

class RestoreRecoveryService:
    def __init__(self, ticket_path, *, ticket_pin):
        self.ticket_path = Path(ticket_path)
        response.digest(ticket_pin)
        self.ticket_pin = ticket_pin  # Trusted caller retains pin outside untrusted ticket bytes.

    def _ticket(self):
        raw = self.ticket_path.read_bytes()
        response.require(hashlib.sha256(raw).hexdigest() == self.ticket_pin, 'ticket changed')
        ticket = strict_json(raw)
        response.fields(ticket, {'schema', 'original_request', 'resources', 'root', 'scene_file'})
        response.require(ticket['schema'] == 'scratch-restore-recovery-ticket-v0', 'ticket schema mismatch')
        validated, _ = make_ticket(ticket['original_request'], ticket['resources'],
                                   root=ticket['root'], scene_file=ticket['scene_file'])
        response.require(validated == canonical(ticket), 'invalid ticket')
        return ticket

    def _proof(self, ticket, observed):
        original, resources = ticket['original_request'], ticket['resources']
        binding = original['requested_binding']
        fingerprint = request.semantic_hash(original)
        hashes, snapshots = {}, {}
        for kind in ('target', 'protection'):
            path = safe_path(ticket['root'], resources[kind]['path'])
            raw = path.read_bytes()
            hashes[kind] = hashlib.sha256(raw).hexdigest()
            response.require(hashes[kind] == original['payload'][kind+'_sha256'], 'resource changed')
            snapshots[kind] = strict_json(raw)
            validate_checkpoint(snapshots[kind], binding)
        for key, field in (('intent', 'intent_path'), ('working', 'working_path')):
            raw = safe_path(ticket['root'], resources[field]).read_bytes()
            hashes[key] = hashlib.sha256(raw).hexdigest()
            snapshots[key] = strict_json(raw)
        intent, work = snapshots['intent'], snapshots['working']
        response.require(intent['schema'] == 'scratch-restore-intent-v0' and
                         intent['command_id'] == original['command_id'] and intent['request_hash'] == fingerprint and
                         intent['context'] == binding['obs_context_id'] and intent['source_uuid'] == binding['obs_source_uuid'] and
                         intent['installation_id'] == binding['installation_id'] and intent['filter_instance_id'] == binding['filter_instance_id'] and
                         type(intent['base_revision']) is int and intent['base_revision'] == original['expected_revision'] and
                         intent['target_sha256'] == hashes['target'] and intent['protection_sha256'] == hashes['protection'],
                         'intent does not match scoped request')
        validate_checkpoint(work, binding)
        response.require(snapshots['protection']['observed_revision'] == original['expected_revision'], 'wrong protection revision')
        response.require(work['observed_revision'] == original['expected_revision']+1 and
                         work['params'] == snapshots['target']['params'], 'wrong working checkpoint')
        scene = strict_json(Path(ticket['scene_file']).read_bytes())
        response.require(scene['modules']['yx_p4_context']['obs_context_id'] == binding['obs_context_id'], 'disk context changed')
        sources = [s for s in scene['sources'] if s.get('uuid') == binding['obs_source_uuid']]
        response.require(len(sources) == 1, 'disk source ambiguous')
        filters = [f for f in sources[0].get('filters', []) if f.get('id') == 'p4-identity-filter']
        response.require(len(filters) == 1 and filters[0]['settings']['p4_filter_instance_id'] == binding['filter_instance_id'], 'disk filter changed')
        live = filters[0]['settings']['yx_p4_product']
        response.revision(live['revision'])
        for key in ('a', 'b'):
            response.require(type(live[key]) is int and 0 <= live[key] <= 100, 'invalid disk parameter')
        response.require(live['schema'] == 'scratch-product-v0' and live['algorithm'] == 'no-render-v0' and
                         live['input'] == 'scratch-input-v0' and
                         live['state_hash'] == checkpoint_state_hash(dict(a=live['a'], b=live['b'])), 'invalid disk state')
        ack = live['receipts'][original['command_id']]
        response.revision(ack['result_revision'])
        response.require(ack['request_hash'] == fingerprint and ack['result_revision'] == work['observed_revision'] and
                         ack['result_hash'] == work['state_hash'], 'disk receipt mismatch')
        # Conservative current-state proof only. Historical committed with newer
        # edits remains unsupported; never substitute observation for old result.
        response.require(observed['result'] == dict(revision=work['observed_revision'], state_hash=work['state_hash']) and
                         observed['observed'] is not None and observed['observed']['revision'] == live['revision'] == work['observed_revision'] and
                         observed['observed']['state_hash'] == live['state_hash'] == work['state_hash'] and
                         observed['observed']['input_semantics_hash'] == original['input_semantics_hash'], 'live/disk/work divergence')
        hashes['disk_product'] = hashlib.sha256(canonical(live)).hexdigest()
        return dict(schema='scratch-restore-completion-v0', binding=binding, command_id=original['command_id'],
                    request_hash=fingerprint, result=copy.deepcopy(observed['result']),
                    evidence_hashes=hashes, persistence_scope='process_restart_readback')

    def inspect(self, raw_query_response, *, query, restart_verified=False):
        """Read-only. restart_verified is trusted harness provenance, never JSON."""
        request.validate(query)
        response.require(query['operation'] == 'query' and type(restart_verified) is bool, 'invalid query context')
        gate = response.RecoveryResultGate()
        observed = gate.consume(raw_query_response, request_id=query['request_id'], command_id=query['command_id'],
                                requested_binding=query['requested_binding'], expected_request_hash=query['expected_request_hash'])
        result = copy.deepcopy(observed)
        if result['request_status'] == 'rejected':
            return response.encode(result)
        known = result['execution_status'] == 'accepted'
        result.update(outcome='unknown', persistence_status='unknown', persistence_scope='none',
                      reason='evidence_incomplete_or_divergent', write_gate='blocked')
        # Do not expose unrelated ticket information for a foreign/mismatched query.
        try:
            ticket = self._ticket()
            original = ticket['original_request']
            response.require(query['requested_binding'] == original['requested_binding'] and
                             query['command_id'] == original['command_id'] and
                             query['expected_request_hash'] == request.semantic_hash(original), 'ticket correlation mismatch')
            response.require(restart_verified and known, 'no restarted acceptance evidence')
            proof = self._proof(ticket, observed)
            completion_path = safe_path(ticket['root'], Path(ticket['root'])/'completion.json')
            if not completion_path.exists():
                result['reason'] = 'saved_state_without_completion_record'
            elif strict_json(completion_path.read_bytes()) == proof:
                result.update(outcome='committed', persistence_status='confirmed',
                              persistence_scope='process_restart_readback', reason='completion_verified')
            else:
                result['reason'] = 'invalid_completion_evidence'
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            pass  # Incomplete evidence never grants ready or causes a write.
        return response.encode(result)

    def confirm(self, raw_query_response, *, query, restart_verified=False, session_can_confirm=False, fault=None):
        """Explicit service operation. Queries never call this method."""
        response.require(type(session_can_confirm) is bool and session_can_confirm and
                         type(restart_verified) is bool and restart_verified, 'confirmation not authorized')
        request.validate(query)
        response.require(query['operation'] == 'query', 'confirmation needs read-only query')
        ticket = self._ticket()
        original = ticket['original_request']
        response.require(query['requested_binding'] == original['requested_binding'] and
                         query['command_id'] == original['command_id'] and
                         query['expected_request_hash'] == request.semantic_hash(original), 'confirmation scope mismatch')
        observed = response.RecoveryResultGate().consume(raw_query_response, request_id=query['request_id'],
                    command_id=query['command_id'], requested_binding=query['requested_binding'],
                    expected_request_hash=query['expected_request_hash'])
        response.require(observed['request_status'] == 'handled' and observed['execution_status'] == 'accepted', 'no known acceptance')
        proof = self._proof(ticket, observed)
        path = safe_path(ticket['root'], Path(ticket['root'])/'completion.json')
        def stage(name):
            if fault:
                fault(name)  # Trusted lab fault hook, never accepted from request JSON.
        try:
            publish_completion_record(ticket['root'], path, proof, fault=fault)
        except OSError:
            uncertain = response.decode(self.inspect(raw_query_response, query=query, restart_verified=True))
            uncertain.update(outcome='unknown', execution_status='accepted', persistence_status='unknown',
                             persistence_scope='none', reason='completion_record_unavailable', write_gate='blocked')
            return response.encode(uncertain)
        stage('before_response')
        return self.inspect(raw_query_response, query=query, restart_verified=True)
