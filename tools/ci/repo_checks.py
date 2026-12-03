"""Tracked-file hygiene; heuristic credential guard, not a full secret scanner."""
import ast
import hashlib
import json
import re
from pathlib import Path

class CheckFailure(ValueError):
    pass

SECRET = re.compile(r'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:proj-)?[A-Za-z0-9_-]{25,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
PRIVATE = ('review/runtime-private/', 'review/intake/private/', '.ci-deps/', '.ci-output/')
BINARY = {'.dll','.exe','.obj','.pdb','.lib','.exp','.bin','.mp4','.mkv','.mov','.zip','.pem','.key'}

def pairs(entries):
    result = {}
    for key,value in entries:
        if key in result:
            raise CheckFailure('duplicate JSON key')
        result[key] = value
    return result

def reject_constant(_):
    raise CheckFailure("nonfinite JSON")

def inspect_file(name, data):
    path = Path(name)
    if name.lower().startswith(PRIVATE) or path.suffix.lower() in BINARY or path.name.lower()=='.env':
        raise CheckFailure('private/binary path forbidden: '+name)
    if path.suffix.lower()=='.png':
        if not name.startswith('review/generated/synthetic-v0/'):
            raise CheckFailure('unreviewed raster path: '+name)
        return
    text = data.decode('utf-8-sig')
    for line_no,line in enumerate(text.splitlines(),1):
        if SECRET.search(line):
            raise CheckFailure(f'potential credential: {name}:{line_no}')
    if path.suffix=='.py':
        ast.parse(text,filename=name)
    elif path.suffix=='.json':
        json.loads(text,object_pairs_hook=pairs,parse_constant=reject_constant)

def check_pins(root):
    pins=json.loads((root/'review/p4-finite-review-input-pins-2026-11-30.json').read_text())
    for name,expected in pins.items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:
            raise CheckFailure('frozen input changed: '+name)
    return len(pins)

def successful_gate(results):
    return bool(results) and all(result=='success' for result in results)
