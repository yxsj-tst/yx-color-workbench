"""Shared texture handle lifecycle gate. No DXGI/OBS I/O."""

from __future__ import annotations

import copy
from dataclasses import dataclass

from yx_cwb_s4.header import (
    ALLOWED_FORMATS,
    FORMAT_BGRA8_UNORM,
    FORMAT_RGBA16F_LE,
)

from .protocol import ProtocolError, as_int, as_str, require

SOURCE_LOCAL_DXGI = "local_dxgi"
SOURCE_CROSSPROC = "crossproc"
SOURCE_MOCK = "mock"
SOURCE_OBS = "obs"
ALLOWED_SOURCES = frozenset({SOURCE_LOCAL_DXGI, SOURCE_CROSSPROC, SOURCE_MOCK, SOURCE_OBS})


@dataclass(frozen=True)
class TextureBinding:
    handle_key: int
    session_token: int
    width: int
    height: int
    format_code: int
    source: str
    retired: bool = False


class SharedTextureGate:
    """Single-consumer shared-texture handle registry for ADR 0007 / docs/113."""

    def __init__(self) -> None:
        self._by_key: dict[int, TextureBinding] = {}
        self._consumer_token: int | None = None
        self._bound_key: int | None = None

    @property
    def bound_key(self) -> int | None:
        return self._bound_key

    @property
    def consumer_token(self) -> int | None:
        return self._consumer_token

    def publish(
        self,
        *,
        handle_key: int,
        session_token: int,
        width: int,
        height: int,
        format_code: int,
        source: str = SOURCE_MOCK,
    ) -> TextureBinding:
        handle_key = as_int(handle_key, label="handle_key", minimum=1)
        session_token = as_int(session_token, label="session_token", minimum=1)
        width = as_int(width, label="width", minimum=1)
        height = as_int(height, label="height", minimum=1)
        format_code = as_int(format_code, label="format_code", minimum=1)
        require(format_code in ALLOWED_FORMATS, "unsupported format_code")
        source = as_str(source, label="source", allowed=ALLOWED_SOURCES)
        existing = self._by_key.get(handle_key)
        if existing is not None and not existing.retired:
            raise ProtocolError("handle_key already published")
        binding = TextureBinding(
            handle_key=handle_key,
            session_token=session_token,
            width=width,
            height=height,
            format_code=format_code,
            source=source,
        )
        self._by_key[handle_key] = binding
        return binding

    def retire(self, handle_key: int) -> None:
        handle_key = as_int(handle_key, label="handle_key", minimum=1)
        binding = self._by_key.get(handle_key)
        require(binding is not None, "unknown handle_key")
        self._by_key[handle_key] = TextureBinding(
            handle_key=binding.handle_key,
            session_token=binding.session_token,
            width=binding.width,
            height=binding.height,
            format_code=binding.format_code,
            source=binding.source,
            retired=True,
        )
        if self._bound_key == handle_key:
            self._bound_key = None
            self._consumer_token = None

    def bind_consumer(self, *, session_token: int, handle_key: int) -> dict:
        session_token = as_int(session_token, label="session_token", minimum=1)
        handle_key = as_int(handle_key, label="handle_key", minimum=1)
        binding = self._by_key.get(handle_key)
        if binding is None:
            return {"status": "unavailable", "reason": "unknown_handle"}
        if binding.retired:
            return {"status": "unavailable", "reason": "retired"}
        if binding.session_token != session_token:
            return {"status": "unavailable", "reason": "token_mismatch"}
        if (
            self._consumer_token is not None
            and self._bound_key is not None
            and (self._consumer_token != session_token or self._bound_key != handle_key)
        ):
            return {"status": "unavailable", "reason": "consumer_busy"}
        self._consumer_token = session_token
        self._bound_key = handle_key
        return {
            "status": "bound",
            "reason": "ok",
            "handle_key": handle_key,
            "session_token": session_token,
            "width": binding.width,
            "height": binding.height,
            "format_code": binding.format_code,
            "source": binding.source,
        }

    def unbind_consumer(self) -> None:
        self._consumer_token = None
        self._bound_key = None

    def availability(self) -> dict:
        if self._bound_key is None or self._consumer_token is None:
            return {"status": "unavailable", "reason": "unbound"}
        binding = self._by_key.get(self._bound_key)
        if binding is None:
            return {"status": "unavailable", "reason": "unknown_handle"}
        if binding.retired:
            return {"status": "unavailable", "reason": "retired"}
        if binding.session_token != self._consumer_token:
            return {"status": "unavailable", "reason": "token_mismatch"}
        return {
            "status": "live",
            "reason": "ok",
            "handle_key": binding.handle_key,
            "session_token": binding.session_token,
            "width": binding.width,
            "height": binding.height,
            "format_code": binding.format_code,
            "source": binding.source,
            "format_label": (
                "RGBA16F_LE"
                if binding.format_code == FORMAT_RGBA16F_LE
                else "BGRA8_UNORM"
                if binding.format_code == FORMAT_BGRA8_UNORM
                else "unknown"
            ),
        }

    def inspect(self) -> dict:
        return {
            "bound_key": self._bound_key,
            "consumer_token": self._consumer_token,
            "bindings": {
                str(key): copy.deepcopy(binding.__dict__)
                for key, binding in self._by_key.items()
            },
            "availability": self.availability(),
        }


__all__ = [
    "SharedTextureGate",
    "TextureBinding",
    "ProtocolError",
    "SOURCE_LOCAL_DXGI",
    "SOURCE_CROSSPROC",
    "SOURCE_MOCK",
    "SOURCE_OBS",
    "ALLOWED_SOURCES",
]
