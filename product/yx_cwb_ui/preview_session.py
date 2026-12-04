"""UI-S4 preview session adapter via S4 consumer gate. No GPU / shared texture."""

from __future__ import annotations

import copy
import time
from dataclasses import replace

from yx_cwb_s4 import (
    DEFAULT_HEARTBEAT_TIMEOUT_MS,
    STAGE_GRADED,
    STAGE_RAW,
    PreviewSessionConsumer,
    SessionHeader,
    make_live_header,
    new_session_token,
    validate_header,
    with_heartbeat,
)
from yx_cwb_s4 import ProtocolError as S4ProtocolError

from .protocol import ProtocolError


def _stage_code(mode: str) -> int:
    if mode == "graded":
        return STAGE_GRADED
    if mode == "raw":
        return STAGE_RAW
    raise ProtocolError("preview_mode must be raw|graded")


def _ui_error(exc: BaseException) -> ProtocolError:
    if isinstance(exc, ProtocolError):
        return exc
    return ProtocolError(str(exc))


class UiPreviewSession:
    """In-process S4 consumer used by UI C region. Session state only."""

    def __init__(
        self,
        *,
        heartbeat_timeout_ms: int = DEFAULT_HEARTBEAT_TIMEOUT_MS,
        clock_ms=None,
    ) -> None:
        self._timeout_ms = heartbeat_timeout_ms
        self._consumer = PreviewSessionConsumer(heartbeat_timeout_ms=heartbeat_timeout_ms)
        self._header: SessionHeader | None = None
        self._clock_ms = clock_ms if clock_ms is not None else (lambda: int(time.monotonic() * 1000))
        self._last_error: str | None = None
        self._retired_tokens: set[int] = set()

    @property
    def active_token(self) -> int | None:
        return self._consumer.active_token

    @property
    def heartbeat_timeout_ms(self) -> int:
        return int(self._timeout_ms)

    @property
    def header(self) -> SessionHeader | None:
        return self._header

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def _now(self, now_ms: int | None) -> int:
        if now_ms is None:
            return int(self._clock_ms())
        return int(now_ms)

    def _fresh_token(self, *, forbidden: int | None = None) -> int:
        while True:
            token = new_session_token(forbidden=forbidden)
            if token not in self._retired_tokens:
                return token

    def _reject_retired(self, token: int) -> None:
        if token in self._retired_tokens:
            raise ProtocolError("session_token already used")

    def open(
        self,
        header: SessionHeader | None = None,
        *,
        mode: str = "raw",
        now_ms: int | None = None,
        width: int = 1280,
        height: int = 720,
        short_edge: int = 720,
        with_frame: bool = True,
    ) -> dict:
        tick = self._now(now_ms)
        try:
            if header is None:
                header = make_live_header(
                    session_token=self._fresh_token(),
                    heartbeat_tick_ms=tick,
                    width=width if with_frame else 0,
                    height=height if with_frame else 0,
                    short_edge=short_edge if with_frame else 0,
                    stage=_stage_code(mode),
                    gpu_handle_key=1 if with_frame else 0,
                    frame_seq=1 if with_frame else 0,
                )
            else:
                self._reject_retired(header.session_token)
            opened = self._consumer.open_session(header)
            self._header = opened
            self._last_error = None
        except (ProtocolError, S4ProtocolError) as exc:
            err = _ui_error(exc)
            self._last_error = str(err)
            raise err from exc
        return self.snapshot(now_ms=tick)

    def reconnect(
        self,
        *,
        mode: str = "raw",
        now_ms: int | None = None,
        with_frame: bool = True,
    ) -> dict:
        tick = self._now(now_ms)
        prev = self._header
        width = prev.width if prev is not None and with_frame else (1280 if with_frame else 0)
        height = prev.height if prev is not None and with_frame else (720 if with_frame else 0)
        short_edge = prev.short_edge if prev is not None and with_frame else (720 if with_frame else 0)
        try:
            header = make_live_header(
                session_token=self._fresh_token(forbidden=self._consumer.active_token),
                heartbeat_tick_ms=tick,
                width=width,
                height=height,
                short_edge=short_edge,
                stage=_stage_code(mode),
                gpu_handle_key=1 if with_frame else 0,
                frame_seq=(prev.frame_seq + 1) if prev is not None else 1,
            )
            opened = self._consumer.reconnect(header)
            if prev is not None:
                self._retired_tokens.add(prev.session_token)
            self._header = opened
            self._last_error = None
        except (ProtocolError, S4ProtocolError) as exc:
            err = _ui_error(exc)
            self._last_error = str(err)
            raise err from exc
        return self.snapshot(now_ms=tick)

    def tick_heartbeat(
        self,
        *,
        now_ms: int | None = None,
        producer_alive: bool = True,
        bump_frame: bool = False,
    ) -> dict:
        if self._header is None or self._consumer.active_token is None:
            raise ProtocolError("preview session not open")
        tick = self._now(now_ms)
        header = with_heartbeat(
            self._header,
            tick_ms=tick,
            producer_alive=producer_alive,
        )
        if bump_frame:
            header = validate_header(
                replace(header, frame_seq=int(header.frame_seq) + 1)
            )
        self._header = header
        self._last_error = None
        return self.snapshot(now_ms=tick)

    def apply_mode(self, mode: str) -> dict:
        """Keep open-session header stage aligned with UI preview mode."""
        stage = _stage_code(mode)
        if self._header is not None:
            self._header = validate_header(replace(self._header, stage=stage))
        return self.snapshot(mode=mode)

    def close(self) -> dict:
        token = self._consumer.active_token
        self._consumer.close()
        if token is not None:
            self._retired_tokens.add(token)
        # Fresh consumer so UI can open again; retired tokens retained on adapter.
        self._consumer = PreviewSessionConsumer(heartbeat_timeout_ms=self._timeout_ms)
        self._header = None
        self._last_error = None
        return self.snapshot(now_ms=self._now(None))

    def snapshot(self, *, now_ms: int | None = None, mode: str = "raw") -> dict:
        tick = self._now(now_ms)
        token = self._consumer.active_token
        if self._header is None or token is None:
            return {
                "status": "unavailable",
                "reason": "unbound",
                "mode": mode,
                "session_token": None,
                "frame_seq": 0,
                "width": 0,
                "height": 0,
                "short_edge": 0,
                "stage": _stage_code(mode),
                "producer_alive": False,
                "heartbeat_tick_ms": 0,
                "now_ms": tick,
                "has_frame": False,
                "last_error": self._last_error,
                "session_open": False,
            }
        avail = self._consumer.availability(self._header, now_ms=tick)
        live = avail.get("status") == "live"
        return {
            "status": avail["status"],
            "reason": avail["reason"],
            "mode": mode,
            "session_token": token,
            "frame_seq": int(self._header.frame_seq),
            "width": int(avail.get("width", self._header.width)),
            "height": int(avail.get("height", self._header.height)),
            "short_edge": int(avail.get("short_edge", self._header.short_edge)),
            "stage": int(avail.get("stage", self._header.stage)),
            "producer_alive": bool(self._header.producer_alive),
            "heartbeat_tick_ms": int(self._header.heartbeat_tick_ms),
            "now_ms": tick,
            "has_frame": live,
            "last_error": self._last_error,
            "session_open": True,
            "detail": avail.get("detail"),
        }

    def inspect(self) -> dict:
        return copy.deepcopy(self.snapshot())


__all__ = ["UiPreviewSession", "ProtocolError"]
