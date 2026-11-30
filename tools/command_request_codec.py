"""Experimental integer-only request profile. No OBS, filesystem authority or IPC."""
import hashlib
import json
import re

from command_result_codec import (MAX_BYTES, ProtocolError, _pairs, binding,
                                  digest, fields, identifier, require, revision)

SCHEMA = 'yx-color-workbench.scratch-command-request.v0-draft'
COMPATIBILITY = {'parameter_schema': 'scratch-product-v0', 'algorithm': 'no-render-v0'}
COMMON = {'schema', 'operation', 'request_id', 'command_id', 'requested_binding'}
SUBMIT = {'input_semantics_hash', 'compatibility', 'expected_revision', 'action', 'payload'}


def validate(message):
    require(type(message) is dict, 'request must be an object')
    operation = message.get('operation')
    require(type(operation) is str and operation in ('submit', 'query'), 'unsupported operation')
    fields(message, COMMON | (SUBMIT if operation == 'submit' else {'expected_request_hash'}))
    require(message['schema'] == SCHEMA, 'unsupported request schema')
    identifier(message['request_id'])
    require(type(message['command_id']) is str and
            re.fullmatch('[A-Za-z0-9_-]{1,63}', message['command_id']) is not None,
            'invalid command ID')
    binding(message['requested_binding'])
    if operation == 'query':
        digest(message['expected_request_hash'])
    else:
        digest(message['input_semantics_hash'])
        fields(message['compatibility'], set(COMPATIBILITY))
        for value in message['compatibility'].values():
            require(type(value) is str and 1 <= len(value) <= 64, 'invalid compatibility value')
        revision(message['expected_revision'])
        require(message['action'] in ('set_scratch', 'restore_scratch'), 'unsupported action')
        if message['action'] == 'set_scratch':
            fields(message['payload'], {'a', 'b'})
            for value in message['payload'].values():
                require(type(value) is int and 0 <= value <= 100, 'invalid scratch integer')
        else:
            fields(message['payload'], {'target_resource_id', 'target_sha256',
                                        'protection_resource_id', 'protection_sha256'})
            identifier(message['payload']['target_resource_id'])
            identifier(message['payload']['protection_resource_id'])
            digest(message['payload']['target_sha256'])
            digest(message['payload']['protection_sha256'])
            require(message['payload']['target_resource_id'] != message['payload']['protection_resource_id'],
                    'target and protection must be distinct resources')
    return message


def decode(raw):
    require(type(raw) in (str, bytes), 'request must be UTF-8 JSON')
    try:
        encoded = raw.encode('utf-8') if type(raw) is str else raw
        require(len(encoded) <= MAX_BYTES, 'request too large')
        def constant(_):
            raise ProtocolError('non-finite JSON constant')
        return validate(json.loads(encoded.decode('utf-8'), object_pairs_hook=_pairs,
                                   parse_constant=constant))
    except (UnicodeError, ValueError, RecursionError, TypeError) as exc:
        raise ProtocolError('invalid request') from exc


def encode(message):
    validate(message)
    result = json.dumps(message, ensure_ascii=False, allow_nan=False,
                        sort_keys=True, separators=(',', ':'))
    require(len(result.encode('utf-8')) <= MAX_BYTES, 'request too large')
    return result


def semantic_hash(message):
    validate(message)
    require(message['operation'] == 'submit', 'only submissions have semantic hashes')
    semantic = {key: message[key] for key in SUBMIT | {'requested_binding'}}
    # Explicit domain separation; this is not the existing C probe fingerprint.
    canonical = json.dumps(semantic, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return hashlib.sha256((SCHEMA + '\n' + canonical).encode('ascii')).hexdigest()
