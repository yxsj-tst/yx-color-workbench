"""Readonly bridge to pinned query slots in an isolated, already running OBS.

Mailbox is lab plumbing; process handle and ready incarnation prevent stale data.
No arbitrary OBS command or request-selected path reaches this adapter.
"""
import ctypes
import json
from pathlib import Path
import time

from command_result_codec import RecoveryResultGate, require
from command_request_codec import decode


def consumed_cursor(entries, results_path, trigger_path):
    results = Path(results_path)
    previous = results.read_bytes() if results.exists() else b''
    require(not previous or previous.endswith(b'\n'), 'incomplete previous native response')
    lines = previous.splitlines()
    require(len(lines) <= len(entries), 'native response count exceeds query slots')
    for i, raw in enumerate(lines):
        saved = entries[i]['request']
        RecoveryResultGate().consume(raw, request_id=saved['request_id'], command_id=saved['command_id'],
            requested_binding=saved['requested_binding'], expected_request_hash=saved['expected_request_hash'])
    trigger = Path(trigger_path)
    requested = int(trigger.read_text(encoding='ascii')) if trigger.exists() else 0
    # If an old broker left a request in flight, do not mistake its late reply
    # for this broker's first read. Fail closed rather than skip/replay slots.
    require(requested == len(lines), 'unresolved native request during broker restart')
    return len(lines)


class LiveObsObservation:
    kind = 'live_obs_settings_observation'

    def __init__(self, config):
        self.config = config
        self.ready = json.loads(Path(config['ready']).read_bytes())
        require(self.ready['pid'] == config['pid'], 'unexpected OBS process')
        self.entries = json.loads(Path(config['batch']).read_bytes())['entries']
        self.index = consumed_cursor(self.entries, config['results'], config['trigger'])
        self.reads = 0
        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        self.kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        self.kernel.OpenProcess.restype = ctypes.c_void_p
        self.kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.kernel.WaitForSingleObject.restype = ctypes.c_ulong
        self.kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self.handle = self.kernel.OpenProcess(0x100000, False, config['pid'])
        require(bool(self.handle), 'cannot observe original process lifetime')
        # Old lines only establish the consumed cursor. read() always triggers
        # a new slot; never return a prior response as a new live observation.

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None

    def alive(self):
        return bool(self.handle) and self.kernel.WaitForSingleObject(self.handle, 0) == 258

    def read(self):
        self.reads += 1
        if not self.alive() or self.index >= len(self.entries):
            return None
        if json.loads(Path(self.config['ready']).read_bytes()) != self.ready:
            return None
        message = decode(json.dumps(self.entries[self.index]['request']).encode())
        self.index += 1
        trigger = Path(self.config['trigger'])
        pending = trigger.with_suffix('.tmp')
        pending.write_text(str(self.index), encoding='ascii')
        pending.replace(trigger)
        end = time.monotonic() + 3
        result_path = Path(self.config['results'])
        while time.monotonic() < end and self.alive():
            if result_path.exists():
                lines = result_path.read_bytes().splitlines(keepends=True)
                if len(lines) >= self.index and lines[self.index-1].endswith(b'\n'):
                    raw = lines[self.index-1]
                    value = RecoveryResultGate().consume(raw, request_id=message['request_id'],
                        command_id=message['command_id'], requested_binding=message['requested_binding'],
                        expected_request_hash=message['expected_request_hash'])
                    if value['request_status'] == 'rejected':
                        return None
                    return value['observed']
            time.sleep(0.02)
        return None
