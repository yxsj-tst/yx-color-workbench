"""P7 S4: CWBP preview session header and consumer availability gate."""

from .header import (
    DEFAULT_HEARTBEAT_TIMEOUT_MS,
    FORMAT_BGRA8_UNORM,
    FORMAT_RGBA16F_LE,
    HEADER_SIZE,
    MAGIC,
    SHORT_EDGE_MAX,
    SHORT_EDGE_MIN,
    STAGE_GRADED,
    STAGE_RAW,
    VERSION,
    SessionHeader,
    normalize_short_edge,
    pack_header,
    unpack_header,
    validate_header,
)
from .protocol import ProtocolError
from .session import (
    PreviewSessionConsumer,
    encode_for_transport,
    make_live_header,
    new_session_token,
    with_heartbeat,
)

__all__ = [
    "MAGIC",
    "VERSION",
    "HEADER_SIZE",
    "DEFAULT_HEARTBEAT_TIMEOUT_MS",
    "SHORT_EDGE_MIN",
    "SHORT_EDGE_MAX",
    "FORMAT_RGBA16F_LE",
    "FORMAT_BGRA8_UNORM",
    "STAGE_RAW",
    "STAGE_GRADED",
    "SessionHeader",
    "ProtocolError",
    "normalize_short_edge",
    "pack_header",
    "unpack_header",
    "validate_header",
    "PreviewSessionConsumer",
    "new_session_token",
    "make_live_header",
    "with_heartbeat",
    "encode_for_transport",
]
