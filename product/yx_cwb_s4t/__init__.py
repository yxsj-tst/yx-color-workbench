"""P7 S4T: shared texture handle gate (ADR 0007). No OBS producer."""

from .protocol import ProtocolError
from .texture_gate import (
    ALLOWED_SOURCES,
    SOURCE_CROSSPROC,
    SOURCE_LOCAL_DXGI,
    SOURCE_MOCK,
    SOURCE_OBS,
    SharedTextureGate,
    TextureBinding,
)

__all__ = [
    "ProtocolError",
    "SharedTextureGate",
    "TextureBinding",
    "SOURCE_LOCAL_DXGI",
    "SOURCE_CROSSPROC",
    "SOURCE_MOCK",
    "SOURCE_OBS",
    "ALLOWED_SOURCES",
]
