"""CWBP producer publish layout for named mapping (docs/113). No GPU I/O."""

from __future__ import annotations

from yx_cwb_s4 import (
    HEADER_SIZE,
    SessionHeader,
    pack_header,
    unpack_header,
    validate_header,
)

from .protocol import ProtocolError, as_int, as_str, require

# docs/113 suggested mapping name; Windows Local\\ namespace.
MAPPING_NAME = "Local\\YXColorWorkbenchPreview-v1"
MAPPING_SIZE = HEADER_SIZE

SOURCE_OBS = "obs"
SOURCE_CROSSPROC = "crossproc"
SOURCE_SIM = "sim"
ALLOWED_SOURCES = frozenset({SOURCE_OBS, SOURCE_CROSSPROC, SOURCE_SIM})


def encode_publish(header: SessionHeader) -> bytes:
    header = validate_header(header)
    require(header.gpu_handle_key != 0, "gpu_handle_key required for publish")
    require(header.width > 0 and header.height > 0, "geometry required for publish")
    blob = pack_header(header)
    require(len(blob) == MAPPING_SIZE, "publish blob must be 128 bytes")
    return blob


def decode_publish(blob: bytes) -> SessionHeader:
    require(isinstance(blob, (bytes, bytearray)), "publish blob must be bytes")
    require(len(blob) == MAPPING_SIZE, "publish blob must be exactly 128 bytes")
    header = unpack_header(bytes(blob))
    require(header.gpu_handle_key != 0, "gpu_handle_key required")
    require(header.width > 0 and header.height > 0, "geometry required")
    return header


def publish_snapshot(
    header: SessionHeader,
    *,
    source: str,
    mapping_name: str = MAPPING_NAME,
) -> dict:
    source = as_str(source, label="source", allowed=ALLOWED_SOURCES)
    encoded = encode_publish(header)
    return {
        "mapping_name": mapping_name,
        "mapping_size": MAPPING_SIZE,
        "source": source,
        "session_token": header.session_token,
        "gpu_handle_key": as_int(header.gpu_handle_key, label="gpu_handle_key", minimum=1),
        "width": header.width,
        "height": header.height,
        "format_code": header.format_code,
        "frame_seq": header.frame_seq,
        "blob_sha16": __import__("hashlib").sha256(encoded).hexdigest()[:16],
    }


__all__ = [
    "MAPPING_NAME",
    "MAPPING_SIZE",
    "SOURCE_OBS",
    "SOURCE_CROSSPROC",
    "SOURCE_SIM",
    "ALLOWED_SOURCES",
    "encode_publish",
    "decode_publish",
    "publish_snapshot",
    "ProtocolError",
]
