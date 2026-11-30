"""Trusted lab gateway: strictly parse requests before producing a pinned batch.

This file mailbox is not a production IPC or authentication implementation.
The OBS execution side independently verifies digest, live identity and revision.
"""
import hashlib
import json
from command_request_codec import decode, semantic_hash
from command_result_codec import require


def prepare_batch(raw_requests):
    require(type(raw_requests) is list and 1 <= len(raw_requests) <= 64, 'invalid batch size')
    entries = []
    for raw in raw_requests:
        message = decode(raw)
        entries.append(dict(request=message, semantic_hash=semantic_hash(message)
                            if message['operation'] == 'submit' else None))
    content = json.dumps(dict(schema='scratch-pinned-batch-v0', entries=entries),
                         sort_keys=True, separators=(',', ':')).encode('utf-8')
    return content, hashlib.sha256(content).hexdigest()
