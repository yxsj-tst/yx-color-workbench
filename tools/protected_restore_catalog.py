"""Windows-user DPAPI catalog for lab read-only recovery ticket resolution.

No client JSON authority, directory adoption, write-ready grant or anti-rollback.
Single trusted writer only. Explicit bootstrap/enrollment is distinct from load.
"""
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import re
import uuid

import command_request_codec as request
from command_result_codec import binding, digest, fields, identifier, require, revision
from restore_recovery_service import RestoreRecoveryService, canonical, strict_json
from restore_resource_registry import safe_path

MAX_BLOB = 1024*1024


class Blob(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]


def dpapi(data, entropy, *, decrypt=False):
    require(os.name == 'nt', 'Windows DPAPI required')
    require(type(data) is bytes and 0 < len(data) <= MAX_BLOB, 'invalid protected data size')
    require(type(entropy) is bytes and bool(entropy), 'explicit purpose binding required')
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes, kernel.LocalFree.restype = [ctypes.c_void_p], ctypes.c_void_p
    if decrypt:
        call = crypt.CryptUnprotectData
        call.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob), ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    else:
        call = crypt.CryptProtectData
        call.argtypes = [ctypes.POINTER(Blob), wintypes.LPCWSTR, ctypes.POINTER(Blob), ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    call.restype = wintypes.BOOL
    data_buffer, entropy_buffer = ctypes.create_string_buffer(data), ctypes.create_string_buffer(entropy)
    source = Blob(len(data), ctypes.cast(data_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    purpose = Blob(len(entropy), ctypes.cast(entropy_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    # UI_FORBIDDEN only; deliberately no LOCAL_MACHINE flag.
    ok = call(ctypes.byref(source), None if decrypt else 'YX scratch restore catalog v0',
              ctypes.byref(purpose), None, None, 1, ctypes.byref(output))
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        require(0 < output.cbData <= MAX_BLOB, 'invalid DPAPI output size')
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        kernel.LocalFree(output.pbData)


class ProtectedRestoreCatalog:
    def __init__(self, root, *, installation_id):
        identifier(installation_id)
        self.root = Path(root).absolute()
        safe_path(self.root, self.root)
        self.path = safe_path(self.root, self.root/'catalog.dpapi')
        self.installation = installation_id
        self.entropy = hashlib.sha256(canonical(dict(purpose='yx-scratch-restore-catalog-v0',
                                   root=str(self.root.resolve()).casefold(), installation_id=installation_id))).digest()

    def _validate(self, value):
        fields(value, {'schema', 'installation_id', 'root', 'generation', 'entries'})
        require(value['schema'] == 'scratch-protected-restore-catalog-v0' and
                value['installation_id'] == self.installation and
                value['root'] == str(self.root.resolve()), 'catalog scope mismatch')
        revision(value['generation'])
        require(type(value['entries']) is dict and len(value['entries']) <= 64, 'invalid catalog entries')
        scopes = set()
        for ticket_id, entry in value['entries'].items():
            identifier(ticket_id)
            fields(entry, {'relative_ticket', 'ticket_pin', 'binding', 'command_id', 'request_hash'})
            binding(entry['binding'])
            require(entry['binding']['installation_id'] == self.installation, 'foreign catalog entry')
            digest(entry['ticket_pin']); digest(entry['request_hash'])
            require(type(entry['relative_ticket']) is str, 'invalid relative ticket type')
            relative = Path(entry['relative_ticket'])
            require(not relative.is_absolute() and
                    bool(relative.parts) and '..' not in relative.parts, 'invalid relative ticket path')
            safe_path(self.root, self.root/relative)
            require(type(entry['command_id']) is str and re.fullmatch('[A-Za-z0-9_-]{1,63}', entry['command_id']) is not None,
                    'invalid scoped command')
            scope = (tuple(sorted(entry['binding'].items())), entry['command_id'])
            require(scope not in scopes, 'duplicate scoped command')
            scopes.add(scope)
        return value

    def load(self):
        # Missing catalog is an error, never an invitation to scan or bootstrap.
        safe_path(self.root, self.path)
        return self._validate(strict_json(dpapi(self.path.read_bytes(), self.entropy, decrypt=True)))

    def _save(self, value, fault=None):
        self._validate(value)
        encrypted = dpapi(canonical(value), self.entropy)
        require(strict_json(dpapi(encrypted, self.entropy, decrypt=True)) == value, 'catalog self-check failed')
        temporary = safe_path(self.root, self.root/f'catalog.{uuid.uuid4()}.tmp')
        with temporary.open('xb') as output:
            output.write(encrypted)
            output.flush()
            os.fsync(output.fileno())
        if fault:
            fault('temp_written')
        safe_path(self.root, self.path)
        os.replace(temporary, self.path)
        if fault:
            fault('replaced')

    def bootstrap(self, *, session_can_register=False, fault=None):
        require(type(session_can_register) is bool and session_can_register, 'registration not authorized')
        require(not self.path.exists(), 'catalog already exists; refusing replacement')
        self.root.mkdir(parents=True, exist_ok=True)
        self._save(dict(schema='scratch-protected-restore-catalog-v0', installation_id=self.installation,
                        root=str(self.root.resolve()), generation=0, entries={}), fault)

    def enroll(self, ticket_path, *, ticket_pin, session_can_register=False, fault=None):
        require(type(session_can_register) is bool and session_can_register, 'registration not authorized')
        path = safe_path(self.root, ticket_path)
        service = RestoreRecoveryService(path, ticket_pin=ticket_pin)
        ticket = service._ticket()  # Validate canonical ticket and its externally supplied pin.
        original = ticket['original_request']
        require(original['requested_binding']['installation_id'] == self.installation, 'foreign installation')
        # A ticket may narrow its resource root, never expand outside catalog ownership.
        safe_path(self.root, ticket['root'])
        entry = dict(relative_ticket=str(path.relative_to(self.root)), ticket_pin=ticket_pin,
                     binding=original['requested_binding'], command_id=original['command_id'],
                     request_hash=request.semantic_hash(original))
        catalog = self.load()
        for ticket_id, existing in catalog['entries'].items():
            if (existing['binding'], existing['command_id']) == (entry['binding'], entry['command_id']):
                require(existing == entry, 'scoped catalog conflict')
                return ticket_id
        require(len(catalog['entries']) < 64 and catalog['generation'] < 2**63-1, 'catalog capacity reached')
        ticket_id = str(uuid.uuid4())
        catalog['entries'][ticket_id] = entry
        catalog['generation'] += 1
        self._save(catalog, fault)
        return ticket_id

    def resolve(self, ticket_id):
        identifier(ticket_id)
        catalog = self.load()
        require(ticket_id in catalog['entries'], 'ticket not enrolled')
        entry = catalog['entries'][ticket_id]
        path = safe_path(self.root, self.root/entry['relative_ticket'])
        service = RestoreRecoveryService(path, ticket_pin=entry['ticket_pin'])
        ticket = service._ticket()
        original = ticket['original_request']
        require(original['requested_binding'] == entry['binding'] and original['command_id'] == entry['command_id'] and
                request.semantic_hash(original) == entry['request_hash'], 'resolved ticket scope mismatch')
        safe_path(self.root, ticket['root'])
        return service
