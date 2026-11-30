"""Explicit Win32 pipe ACL and kernel-reported process identity, lab-only.

Single pipe instance, minimal data/attribute rights for this logon SID. Expected
peer identity is supplied by a trusted process launcher, never wire JSON.
This is not application-role authorization or same-user malware resistance.
"""
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
from multiprocessing.connection import PipeConnection, answer_challenge, deliver_challenge
import os

from command_result_codec import require

K = c.WinDLL('kernel32', use_last_error=True)
A = c.WinDLL('advapi32', use_last_error=True)
INVALID = c.c_void_p(-1).value
ACCESS = 0x120183  # read/write data, read/write attributes, READ_CONTROL, SYNCHRONIZE; no create-instance bit.


def api(dll, name, args, restype=w.BOOL):
    function = getattr(dll, name)
    function.argtypes, function.restype = args, restype
    return function


close = api(K, 'CloseHandle', [w.HANDLE])
local_free = api(K, 'LocalFree', [c.c_void_p], c.c_void_p)
open_process = api(K, 'OpenProcess', [w.DWORD, w.BOOL, w.DWORD], w.HANDLE)
wait = api(K, 'WaitForSingleObject', [w.HANDLE, w.DWORD], w.DWORD)
open_token = api(A, 'OpenProcessToken', [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)])
get_token = api(A, 'GetTokenInformation', [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)])
sid_text = api(A, 'ConvertSidToStringSidW', [c.c_void_p, c.POINTER(w.LPWSTR)])
process_times = api(K, 'GetProcessTimes', [w.HANDLE, c.POINTER(w.FILETIME), c.POINTER(w.FILETIME), c.POINTER(w.FILETIME), c.POINTER(w.FILETIME)])
image_name = api(K, 'QueryFullProcessImageNameW', [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)])
get_client_pid = api(K, 'GetNamedPipeClientProcessId', [w.HANDLE, c.POINTER(w.DWORD)])
get_server_pid = api(K, 'GetNamedPipeServerProcessId', [w.HANDLE, c.POINTER(w.DWORD)])


def checked(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


def token_buffer(token, kind):
    size = w.DWORD()
    get_token(token, kind, None, 0, c.byref(size))
    require(0 < size.value <= 65536, 'invalid token buffer size')
    buffer = c.create_string_buffer(size.value)
    checked(get_token(token, kind, buffer, size.value, c.byref(size)))
    return buffer


def sid_string(pointer):
    text = w.LPWSTR()
    checked(sid_text(pointer, c.byref(text)))
    try:
        return text.value
    finally:
        local_free(text)


class SidAttributes(c.Structure):
    _fields_ = [('sid', c.c_void_p), ('attributes', w.DWORD)]


def identity_from_handle(handle, pid):
    token = w.HANDLE()
    checked(open_token(handle, 8, c.byref(token)))
    try:
        user = token_buffer(token, 1)
        sid = sid_string(c.c_void_p.from_buffer(user).value)
        groups = token_buffer(token, 2)
        count = w.DWORD.from_buffer(groups).value
        offset = (c.sizeof(w.DWORD)+c.alignment(SidAttributes)-1)//c.alignment(SidAttributes)*c.alignment(SidAttributes)
        logon_sid = None
        for index in range(count):
            group = SidAttributes.from_buffer(groups, offset+index*c.sizeof(SidAttributes))
            if group.attributes & 0xC0000000 == 0xC0000000:
                logon_sid = sid_string(group.sid)
        require(logon_sid is not None, 'no logon SID')
        stats = token_buffer(token, 10)
        auth = bytes(stats)[8:16].hex()  # TOKEN_STATISTICS.AuthenticationId LUID, not a client string.
        session = w.DWORD.from_buffer(token_buffer(token, 12)).value
        integrity = token_buffer(token, 25)
        integrity_rid = int(sid_string(c.c_void_p.from_buffer(integrity).value).rsplit('-', 1)[1])
        created, exited, kernel, user_time = w.FILETIME(), w.FILETIME(), w.FILETIME(), w.FILETIME()
        checked(process_times(handle, c.byref(created), c.byref(exited), c.byref(kernel), c.byref(user_time)))
        text, size = c.create_unicode_buffer(32768), w.DWORD(32768)
        checked(image_name(handle, 0, text, c.byref(size)))
        return dict(pid=pid, creation_time=(created.dwHighDateTime << 32)|created.dwLowDateTime,
                    user_sid=sid, logon_sid=logon_sid, authentication_id=auth, terminal_session=session,
                    integrity_rid=integrity_rid, image_path=text.value.casefold())
    finally:
        close(token)


def process_identity(pid):
    handle = open_process(0x1000|0x100000, False, pid)
    checked(handle)
    try:
        return identity_from_handle(handle, pid)
    finally:
        close(handle)


class PeerIdentityError(PermissionError):
    pass


class PeerGuard:
    def __init__(self, pipe, expected, *, server_side):
        self.handle = None
        pid = w.DWORD()
        checked((get_client_pid if server_side else get_server_pid)(pipe, c.byref(pid)))
        handle = open_process(0x1000|0x100000, False, pid.value)
        checked(handle)
        try:
            actual = identity_from_handle(handle, pid.value)
            if actual != expected or wait(handle, 0) != 258:
                raise PeerIdentityError('kernel peer identity mismatch')
            self.actual, self.handle = actual, handle
        except BaseException:
            close(handle)
            raise

    def alive(self):
        return self.handle is not None and wait(self.handle, 0) == 258

    def close(self):
        if self.handle is not None:
            close(self.handle)
            self.handle = None


class SecurityAttributes(c.Structure):
    _fields_ = [('length', w.DWORD), ('descriptor', c.c_void_p), ('inherit', w.BOOL)]


class Overlapped(c.Structure):
    _fields_ = [('internal', c.c_size_t), ('internal_high', c.c_size_t), ('offset', w.DWORD),
                ('offset_high', w.DWORD), ('event', w.HANDLE)]


convert_sd = api(A, 'ConvertStringSecurityDescriptorToSecurityDescriptorW', [w.LPCWSTR, w.DWORD, c.POINTER(c.c_void_p), c.POINTER(w.DWORD)])
create_pipe = api(K, 'CreateNamedPipeW', [w.LPCWSTR, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, c.POINTER(SecurityAttributes)], w.HANDLE)
connect_pipe = api(K, 'ConnectNamedPipe', [w.HANDLE, c.POINTER(Overlapped)])
disconnect_pipe = api(K, 'DisconnectNamedPipe', [w.HANDLE])
create_event = api(K, 'CreateEventW', [c.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR], w.HANDLE)
overlapped_result = api(K, 'GetOverlappedResult', [w.HANDLE, c.POINTER(Overlapped), c.POINTER(w.DWORD), w.BOOL])
cancel_io = api(K, 'CancelIoEx', [w.HANDLE, c.POINTER(Overlapped)])
duplicate = api(K, 'DuplicateHandle', [w.HANDLE, w.HANDLE, w.HANDLE, c.POINTER(w.HANDLE), w.DWORD, w.BOOL, w.DWORD])
current_process = api(K, 'GetCurrentProcess', [], w.HANDLE)
create_file = api(K, 'CreateFileW', [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE], w.HANDLE)
pipe_state = api(K, 'SetNamedPipeHandleState', [w.HANDLE, c.POINTER(w.DWORD), c.c_void_p, c.c_void_p])


def pipe_acl(handle):
    sd, dacl = c.c_void_p(), c.c_void_p()
    get_security = api(A, 'GetSecurityInfo', [w.HANDLE, c.c_int, w.DWORD, c.c_void_p, c.c_void_p,
                      c.POINTER(c.c_void_p), c.c_void_p, c.POINTER(c.c_void_p)], w.DWORD)
    error = get_security(handle, 6, 4, None, None, c.byref(dacl), None, c.byref(sd))
    if error:
        raise c.WinError(error)
    try:
        require(dacl.value is not None, 'null pipe DACL')
        info = (w.DWORD*3)()
        checked(api(A, 'GetAclInformation', [c.c_void_p, c.c_void_p, w.DWORD, c.c_int])(dacl, info, c.sizeof(info), 2))
        entries = []
        for index in range(info[0]):
            pointer = c.c_void_p()
            checked(api(A, 'GetAce', [c.c_void_p, w.DWORD, c.POINTER(c.c_void_p)])(dacl, index, c.byref(pointer)))
            entries.append(dict(type=c.c_ubyte.from_address(pointer.value).value,
                mask=w.DWORD.from_address(pointer.value+4).value, sid=sid_string(pointer.value+8)))
        control, revision = w.WORD(), w.DWORD()
        checked(api(A, 'GetSecurityDescriptorControl', [c.c_void_p, c.POINTER(w.WORD), c.POINTER(w.DWORD)])(sd, c.byref(control), c.byref(revision)))
        return dict(protected=bool(control.value & 0x1000), entries=entries)
    finally:
        local_free(sd)


def verify_acl(security, logon_sid):
    require(security == dict(protected=True, entries=[dict(type=0, mask=ACCESS, sid=logon_sid)]), 'unexpected pipe DACL')


class VerifiedPipeListener:
    def __init__(self, address, *, expected_peer, authkey):
        require(address.startswith('\\\\.\\pipe\\yx-cwb-verified-'), 'lab pipe namespace required')
        self.expected, self.authkey = expected_peer, authkey
        self.guard, self.connected, self.handle = None, False, None
        owner = process_identity(os.getpid())
        descriptor = c.c_void_p()
        checked(convert_sd(f'D:P(A;;0x{ACCESS:x};;;{owner["logon_sid"]})', 1, c.byref(descriptor), None))
        attributes = SecurityAttributes(c.sizeof(SecurityAttributes), descriptor, False)
        try:
            handle = create_pipe(address, 3|0x40000000|0x80000, 4|2|8, 1, 65536, 65536, 0, c.byref(attributes))
            checked(handle != INVALID)
            self.handle = handle
        finally:
            local_free(descriptor)
        try:
            self.security = pipe_acl(handle)
            verify_acl(self.security, owner['logon_sid'])
        except BaseException:
            self.close()
            raise

    def accept(self):
        if self.guard:
            self.guard.close()
            self.guard = None
        if self.connected:
            checked(disconnect_pipe(self.handle))
        event = create_event(None, True, False, None)
        checked(event)
        ov, count = Overlapped(), w.DWORD()
        ov.event = event
        try:
            ok = connect_pipe(self.handle, c.byref(ov))
            if not ok:
                error = c.get_last_error()
                if error == 997:
                    if wait(event, 10000) != 0:
                        cancel_io(self.handle, c.byref(ov))
                        overlapped_result(self.handle, c.byref(ov), c.byref(count), True)
                        raise TimeoutError('pipe accept timeout')
                    checked(overlapped_result(self.handle, c.byref(ov), c.byref(count), False))
                elif error != 535:
                    raise c.WinError(error)
        finally:
            close(event)
        self.connected = True
        copy_handle = w.HANDLE()
        checked(duplicate(current_process(), self.handle, current_process(), c.byref(copy_handle), 0, False, 2))
        connection = PipeConnection(copy_handle.value)
        try:
            self.guard = PeerGuard(connection.fileno(), self.expected, server_side=True)
            deliver_challenge(connection, self.authkey)
            answer_challenge(connection, self.authkey)
            require(self.guard.alive(), 'peer exited during handshake')
            return connection
        except BaseException:
            connection.close()
            if self.guard:
                self.guard.close()
                self.guard = None
            raise

    def close(self):
        if self.guard:
            self.guard.close()
            self.guard = None
        if self.handle is not None:
            close(self.handle)
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


@contextmanager
def verified_client(address, *, expected_peer, authkey):
    require(address.startswith('\\\\.\\pipe\\yx-cwb-verified-'), 'lab pipe namespace required')
    handle = create_file(address, ACCESS, 0, None, 3, 0x40000000|0x100000|0x10000, None)
    checked(handle != INVALID)
    connection, guard = PipeConnection(handle), None
    try:
        mode = w.DWORD(2)
        checked(pipe_state(handle, c.byref(mode), None, None))
        guard = PeerGuard(handle, expected_peer, server_side=False)
        verify_acl(pipe_acl(handle), expected_peer['logon_sid'])
        answer_challenge(connection, authkey)
        deliver_challenge(connection, authkey)
        require(guard.alive(), 'server exited during handshake')
        connection.verified_peer = guard.actual
        yield connection
    finally:
        connection.close()
        if guard:
            guard.close()
