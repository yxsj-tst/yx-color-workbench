"""Preview session consumer gate. No GPU / OBS I/O."""

from __future__ import annotations

import secrets
from dataclasses import replace

from .header import (
    DEFAULT_HEARTBEAT_TIMEOUT_MS,
    FLAG_PRODUCER_ALIVE,
    FORMAT_RGBA16F_LE,
    SessionHeader,
    pack_header,
    unpack_header,
    validate_header,
)
from .protocol import ProtocolError, as_bool, as_int, require


def new_session_token(*, forbidden: int | None = None) -> int:
    while True:
        token = secrets.randbits(64)
        if token == 0:
            continue
        if forbidden is not None and token == forbidden:
            continue
        return token


def make_live_header(
    *,
    session_token: int | None = None,
    heartbeat_tick_ms: int,
    width: int = 1280,
    height: int = 720,
    short_edge: int = 720,
    format_code: int = FORMAT_RGBA16F_LE,
    stage: int = 0,
    producer_alive: bool = True,
    frame_seq: int = 1,
    producer_pid: int = 1,
    gpu_handle_key: int = 1,
) -> SessionHeader:
    flags = FLAG_PRODUCER_ALIVE if producer_alive else 0
    token = session_token if session_token is not None else new_session_token()
    return validate_header(
        SessionHeader(
            flags=flags,
            producer_pid=as_int(producer_pid, label="producer_pid", minimum=0),
            short_edge=short_edge,
            width=as_int(width, label="width", minimum=0),
            height=as_int(height, label="height", minimum=0),
            format_code=format_code,
            frame_seq=as_int(frame_seq, label="frame_seq", minimum=0),
            session_token=token,
            heartbeat_tick_ms=as_int(heartbeat_tick_ms, label="heartbeat_tick_ms", minimum=0),
            stage=stage,
            gpu_handle_key=as_int(gpu_handle_key, label="gpu_handle_key", minimum=0),
        )
    )


class PreviewSessionConsumer:
    """Single-consumer session tracker for CWBP headers."""

    def __init__(self, *, heartbeat_timeout_ms: int = DEFAULT_HEARTBEAT_TIMEOUT_MS) -> None:
        self._timeout_ms = as_int(heartbeat_timeout_ms, label="heartbeat_timeout_ms", minimum=1)
        self._active_token: int | None = None
        self._retired_tokens: set[int] = set()
        self._closed = False

    @property
    def active_token(self) -> int | None:
        return self._active_token

    def close(self) -> None:
        self._closed = True
        if self._active_token is not None:
            self._retired_tokens.add(self._active_token)
        self._active_token = None

    def open_session(self, header: SessionHeader | bytes) -> SessionHeader:
        require(not self._closed, "consumer closed")
        header = self._coerce(header)
        self._bind_token(header.session_token)
        return header

    def reconnect(self, header: SessionHeader | bytes) -> SessionHeader:
        """Explicit reconnect path: rejects any previously used token."""
        require(not self._closed, "consumer closed")
        header = self._coerce(header)
        self._bind_token(header.session_token)
        return header

    def _bind_token(self, token: int) -> None:
        require(token != 0, "session_token must be non-zero")
        if token == self._active_token or token in self._retired_tokens:
            raise ProtocolError("session_token already used")
        if self._active_token is not None:
            self._retired_tokens.add(self._active_token)
        self._active_token = token

    def availability(self, header: SessionHeader | bytes, *, now_ms: int) -> dict:
        require(not self._closed, "consumer closed")
        now_ms = as_int(now_ms, label="now_ms", minimum=0)
        try:
            header = self._coerce(header)
        except ProtocolError as exc:
            return {"status": "unavailable", "reason": "invalid_header", "detail": str(exc)}

        if self._active_token is None:
            return {"status": "unavailable", "reason": "unbound"}
        if header.session_token != self._active_token:
            return {"status": "unavailable", "reason": "token_mismatch"}
        if not header.producer_alive:
            return {"status": "unavailable", "reason": "producer_gone"}
        age = now_ms - header.heartbeat_tick_ms
        if age > self._timeout_ms:
            return {"status": "unavailable", "reason": "heartbeat_timeout"}
        if age < 0:
            return {"status": "unavailable", "reason": "heartbeat_in_future"}
        if not header.has_geometry or header.gpu_handle_key == 0:
            return {"status": "unavailable", "reason": "no_frame"}
        return {
            "status": "live",
            "reason": "ok",
            "width": header.width,
            "height": header.height,
            "short_edge": header.short_edge,
            "stage": header.stage,
            "frame_seq": header.frame_seq,
            "format_code": header.format_code,
        }

    def _coerce(self, header: SessionHeader | bytes) -> SessionHeader:
        if isinstance(header, (bytes, bytearray)):
            return unpack_header(bytes(header))
        if isinstance(header, SessionHeader):
            return validate_header(header)
        raise ProtocolError("header must be SessionHeader or bytes")


def with_heartbeat(header: SessionHeader, *, tick_ms: int, producer_alive: bool = True) -> SessionHeader:
    flags = FLAG_PRODUCER_ALIVE if as_bool(producer_alive, label="producer_alive") else 0
    return validate_header(
        replace(
            header,
            flags=flags,
            heartbeat_tick_ms=as_int(tick_ms, label="tick_ms", minimum=0),
        )
    )


def encode_for_transport(header: SessionHeader) -> bytes:
    return pack_header(header)
