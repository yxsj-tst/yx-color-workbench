"""CWBP preview session header v1 (docs/113). Pack/unpack only; no GPU."""

from __future__ import annotations

import struct
from dataclasses import dataclass

from .protocol import ProtocolError, as_int, require

MAGIC = 0x43574250  # docs/113 constant table (LE wire bytes != ASCII glyph order)
VERSION = 1
HEADER_SIZE = 128
DEFAULT_HEARTBEAT_TIMEOUT_MS = 2000
SHORT_EDGE_MIN = 720
SHORT_EDGE_MAX = 2160
U32_MAX = 0xFFFFFFFF
U64_MAX = 0xFFFFFFFFFFFFFFFF

FORMAT_RGBA16F_LE = 1
FORMAT_BGRA8_UNORM = 2
ALLOWED_FORMATS = frozenset({FORMAT_RGBA16F_LE, FORMAT_BGRA8_UNORM})

STAGE_RAW = 0
STAGE_GRADED = 1
ALLOWED_STAGES = frozenset({STAGE_RAW, STAGE_GRADED})

FLAG_PRODUCER_ALIVE = 1

# 10×u32 + 6×u64 + 2×u32 + 4×u64 = 128
_STRUCT = struct.Struct("<IIIIIIIIIIQQQQQQIIQQQQ")
require(_STRUCT.size == HEADER_SIZE, "CWBP struct size must be 128")

@dataclass(frozen=True)
class SessionHeader:
    magic: int = MAGIC
    version: int = VERSION
    header_size: int = HEADER_SIZE
    flags: int = 0
    producer_pid: int = 0
    short_edge: int = 0
    width: int = 0
    height: int = 0
    format_code: int = 0
    frame_seq: int = 0
    session_token: int = 0
    heartbeat_tick_ms: int = 0
    capture_id_lo: int = 0
    capture_id_hi: int = 0
    binding_generation: int = 0
    revision: int = 0
    stage: int = STAGE_RAW
    reserved0: int = 0
    gpu_handle_key: int = 0
    sync_state: int = 0
    reserved1: int = 0
    reserved2: int = 0

    @property
    def producer_alive(self) -> bool:
        return bool(self.flags & FLAG_PRODUCER_ALIVE)

    @property
    def has_geometry(self) -> bool:
        return self.width > 0 and self.height > 0


def normalize_short_edge(value: int) -> int:
    value = as_int(value, label="short_edge", minimum=0)
    if value == 0:
        return 0
    if value < SHORT_EDGE_MIN:
        return SHORT_EDGE_MIN
    if value > SHORT_EDGE_MAX:
        return SHORT_EDGE_MAX
    return value


def validate_header(header: SessionHeader) -> SessionHeader:
    require(header.magic == MAGIC, "invalid magic")
    require(header.version == VERSION, "unsupported version")
    require(header.header_size == HEADER_SIZE, "invalid header_size")
    as_int(header.session_token, label="session_token", minimum=1, maximum=U64_MAX)
    require(header.format_code in ALLOWED_FORMATS, "unsupported format_code")
    require(header.stage in ALLOWED_STAGES, "unsupported stage")
    require(header.reserved0 == 0, "reserved0 must be 0")
    require(header.reserved1 == 0, "reserved1 must be 0")
    require(header.reserved2 == 0, "reserved2 must be 0")
    require((header.flags & ~FLAG_PRODUCER_ALIVE) == 0, "unknown flags set")
    as_int(header.flags, label="flags", minimum=0, maximum=U32_MAX)
    as_int(header.producer_pid, label="producer_pid", minimum=0, maximum=U32_MAX)
    as_int(header.width, label="width", minimum=0, maximum=U32_MAX)
    as_int(header.height, label="height", minimum=0, maximum=U32_MAX)
    as_int(header.frame_seq, label="frame_seq", minimum=0, maximum=U32_MAX)
    as_int(header.heartbeat_tick_ms, label="heartbeat_tick_ms", minimum=0, maximum=U64_MAX)
    as_int(header.capture_id_lo, label="capture_id_lo", minimum=0, maximum=U64_MAX)
    as_int(header.capture_id_hi, label="capture_id_hi", minimum=0, maximum=U64_MAX)
    as_int(header.binding_generation, label="binding_generation", minimum=0, maximum=U64_MAX)
    as_int(header.revision, label="revision", minimum=0, maximum=U64_MAX)
    as_int(header.gpu_handle_key, label="gpu_handle_key", minimum=0, maximum=U64_MAX)
    as_int(header.sync_state, label="sync_state", minimum=0, maximum=U64_MAX)
    normalized = normalize_short_edge(header.short_edge)
    if normalized != header.short_edge:
        return SessionHeader(**{**header.__dict__, "short_edge": normalized})
    return header


def pack_header(header: SessionHeader) -> bytes:
    header = validate_header(header)
    try:
        return _STRUCT.pack(
            header.magic,
            header.version,
            header.header_size,
            header.flags,
            header.producer_pid,
            header.short_edge,
            header.width,
            header.height,
            header.format_code,
            header.frame_seq,
            header.session_token,
            header.heartbeat_tick_ms,
            header.capture_id_lo,
            header.capture_id_hi,
            header.binding_generation,
            header.revision,
            header.stage,
            header.reserved0,
            header.gpu_handle_key,
            header.sync_state,
            header.reserved1,
            header.reserved2,
        )
    except struct.error as exc:
        raise ProtocolError(f"header pack overflow: {exc}") from exc


def unpack_header(blob: bytes) -> SessionHeader:
    require(isinstance(blob, (bytes, bytearray)), "header must be bytes")
    require(len(blob) == HEADER_SIZE, "header must be exactly 128 bytes")
    fields = _STRUCT.unpack(blob)
    header = SessionHeader(
        magic=fields[0],
        version=fields[1],
        header_size=fields[2],
        flags=fields[3],
        producer_pid=fields[4],
        short_edge=fields[5],
        width=fields[6],
        height=fields[7],
        format_code=fields[8],
        frame_seq=fields[9],
        session_token=fields[10],
        heartbeat_tick_ms=fields[11],
        capture_id_lo=fields[12],
        capture_id_hi=fields[13],
        binding_generation=fields[14],
        revision=fields[15],
        stage=fields[16],
        reserved0=fields[17],
        gpu_handle_key=fields[18],
        sync_state=fields[19],
        reserved1=fields[20],
        reserved2=fields[21],
    )
    return validate_header(header)
