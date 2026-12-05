"""UI texture adapter: S4T gate + local DXGI + crossproc DXGI consumer. OBS live still separate."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from yx_cwb_s4.header import FORMAT_BGRA8_UNORM
from yx_cwb_s4t import (
    SOURCE_CROSSPROC,
    SOURCE_LOCAL_DXGI,
    SOURCE_MOCK,
    SOURCE_OBS,
    SharedTextureGate,
)

from .protocol import ProtocolError


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _default_probe_exe() -> Path:
    env = os.environ.get("YX_CWB_S4T_DXGI_EXE")
    if env:
        return Path(env)
    return _repo_root() / "review" / "runtime-private" / "s4t-dxgi-shared-roundtrip.exe"


def _default_crossproc_consumer() -> Path:
    env = os.environ.get("YX_CWB_S4P_CONSUMER_EXE")
    if env:
        return Path(env)
    return _repo_root() / "review" / "runtime-private" / "s4p-crossproc-dxgi-consumer.exe"


def _default_crossproc_producer() -> Path:
    env = os.environ.get("YX_CWB_S4P_PRODUCER_EXE")
    if env:
        return Path(env)
    return _repo_root() / "review" / "runtime-private" / "s4p-crossproc-dxgi-producer.exe"


class UiTexturePath:
    """In-process texture gate + DXGI local/crossproc runners for C region."""

    def __init__(
        self,
        gate: SharedTextureGate | None = None,
        *,
        probe_exe: Path | None = None,
        crossproc_consumer: Path | None = None,
        crossproc_producer: Path | None = None,
    ) -> None:
        self._gate = gate if gate is not None else SharedTextureGate()
        self._probe_exe = probe_exe if probe_exe is not None else _default_probe_exe()
        self._crossproc_consumer = (
            crossproc_consumer if crossproc_consumer is not None else _default_crossproc_consumer()
        )
        self._crossproc_producer = (
            crossproc_producer if crossproc_producer is not None else _default_crossproc_producer()
        )
        self._last_probe: dict | None = None
        self._last_crossproc: dict | None = None
        self._pixels: bytes | None = None
        self._pixel_width = 0
        self._pixel_height = 0
        self._handle_seq = 0
        self._obs_producer_live = False

    @property
    def gate(self) -> SharedTextureGate:
        return self._gate

    @property
    def local_dxgi_ok(self) -> bool:
        return bool(
            self._last_probe is not None
            and self._last_probe.get("status") == "pass"
            and self._last_probe.get("pixel_match") is True
        )

    @property
    def crossproc_ok(self) -> bool:
        if self._last_crossproc is None or self._last_crossproc.get("status") != "pass":
            return False
        # Stand-in path requires marker; OBS live path only needs opened pixels.
        if self._last_crossproc.get("standin_producer") is True:
            return self._last_crossproc.get("marker_ok") is True
        return self.pixels_bgra8 is not None or int(self._last_crossproc.get("bytes") or 0) > 0

    @property
    def pixels_bgra8(self) -> tuple[bytes, int, int] | None:
        if self._pixels is None or self._pixel_width <= 0 or self._pixel_height <= 0:
            return None
        return self._pixels, self._pixel_width, self._pixel_height

    def snapshot(self) -> dict:
        avail = self._gate.availability()
        has_pixels = self.pixels_bgra8 is not None
        obs_live = bool(self._obs_producer_live)
        return {
            **avail,
            "gate_wired": True,
            "local_dxgi_ok": self.local_dxgi_ok,
            "crossproc_ok": self.crossproc_ok,
            "has_pixels": has_pixels,
            "obs_producer": obs_live,
            "shared_texture_wired": bool(obs_live and has_pixels and self.crossproc_ok),
            "last_probe": None if self._last_probe is None else dict(self._last_probe),
            "last_crossproc": None if self._last_crossproc is None else dict(self._last_crossproc),
        }

    def mark_obs_producer(self, live: bool) -> None:
        """Explicit OBS→UI live flag; never inferred from crossproc stand-in."""
        self._obs_producer_live = bool(live)

    def publish_mock(self, *, session_token: int, width: int = 64, height: int = 36) -> dict:
        self.clear()
        self._handle_seq += 1
        key = self._handle_seq
        self._gate.publish(
            handle_key=key,
            session_token=session_token,
            width=width,
            height=height,
            format_code=FORMAT_BGRA8_UNORM,
            source=SOURCE_MOCK,
        )
        return self._gate.bind_consumer(session_token=session_token, handle_key=key)

    def clear(self) -> None:
        key = self._gate.bound_key
        self._gate.unbind_consumer()
        if key is not None:
            try:
                self._gate.retire(key)
            except ProtocolError:
                pass
        self._pixels = None
        self._pixel_width = 0
        self._pixel_height = 0
        self._obs_producer_live = False

    def run_local_dxgi_probe(
        self,
        *,
        session_token: int,
        width: int = 64,
        height: int = 36,
        out_dir: Path | None = None,
    ) -> dict:
        exe = self._probe_exe
        if not exe.is_file():
            self._last_probe = {
                "status": "unavailable",
                "reason": "probe_exe_missing",
                "path": str(exe),
                "obs_producer": False,
            }
            return self.snapshot()

        if out_dir is None:
            out_dir = Path(tempfile.mkdtemp(prefix="yx-cwb-s4t-"))
        else:
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)

        try:
            completed = subprocess.run(
                [
                    str(exe),
                    "--out",
                    str(out_dir),
                    "--width",
                    str(width),
                    "--height",
                    str(height),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            self._last_probe = {
                "status": "unavailable",
                "reason": "probe_exec_failed",
                "detail": str(exc),
                "obs_producer": False,
            }
            return self.snapshot()

        json_path = out_dir / "s4t-dxgi-roundtrip.json"
        raw_path = out_dir / "s4t-dxgi-roundtrip.bgra8"
        if not json_path.is_file():
            self._last_probe = {
                "status": "unavailable",
                "reason": "probe_json_missing",
                "exit": completed.returncode,
                "stderr": (completed.stderr or "")[:500],
                "obs_producer": False,
            }
            return self.snapshot()

        try:
            report = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self._last_probe = {
                "status": "unavailable",
                "reason": "probe_json_invalid",
                "detail": str(exc),
                "obs_producer": False,
            }
            return self.snapshot()

        report = dict(report)
        report["exit"] = completed.returncode
        report["obs_producer"] = False
        self._last_probe = report

        if report.get("status") != "pass" or report.get("pixel_match") is not True:
            return self.snapshot()

        try:
            pixels = raw_path.read_bytes()
        except OSError as exc:
            self._last_probe = {
                **report,
                "status": "unavailable",
                "reason": "probe_raw_missing",
                "detail": str(exc),
            }
            return self.snapshot()

        expect = int(width) * int(height) * 4
        if len(pixels) != expect:
            self._last_probe = {
                **report,
                "status": "unavailable",
                "reason": "probe_raw_size_mismatch",
                "bytes": len(pixels),
                "expect": expect,
            }
            return self.snapshot()

        self.clear()
        self._handle_seq += 1
        key = self._handle_seq
        self._gate.publish(
            handle_key=key,
            session_token=session_token,
            width=width,
            height=height,
            format_code=FORMAT_BGRA8_UNORM,
            source=SOURCE_LOCAL_DXGI,
        )
        self._gate.bind_consumer(session_token=session_token, handle_key=key)
        self._pixels = pixels
        self._pixel_width = int(width)
        self._pixel_height = int(height)
        return self.snapshot()

    def run_crossproc_consume(
        self,
        *,
        session_token: int,
        out_dir: Path | None = None,
        start_standin_producer: bool = True,
        require_marker: bool | None = None,
        mark_obs_live: bool = False,
        width: int = 64,
        height: int = 36,
        producer_seconds: int = 8,
    ) -> dict:
        """Consume CWBP mapping via crossproc DXGI consumer; optional stand-in producer."""
        if require_marker is None:
            require_marker = bool(start_standin_producer)
        consumer = self._crossproc_consumer
        if not consumer.is_file():
            self._last_crossproc = {
                "status": "unavailable",
                "reason": "consumer_exe_missing",
                "path": str(consumer),
                "obs_producer": False,
            }
            return self.snapshot()

        if out_dir is None:
            out_dir = Path(tempfile.mkdtemp(prefix="yx-cwb-s4p-"))
        else:
            out_dir = Path(out_dir)
            out_dir.mkdir(parents=True, exist_ok=True)

        producer_proc: subprocess.Popen | None = None
        try:
            if start_standin_producer:
                producer = self._crossproc_producer
                if not producer.is_file():
                    self._last_crossproc = {
                        "status": "unavailable",
                        "reason": "producer_exe_missing",
                        "path": str(producer),
                        "obs_producer": False,
                    }
                    return self.snapshot()
                producer_proc = subprocess.Popen(
                    [
                        str(producer),
                        "--width",
                        str(width),
                        "--height",
                        str(height),
                        "--seconds",
                        str(producer_seconds),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                # Allow mapping publish before consume.
                time.sleep(0.6)
                if producer_proc.poll() is not None:
                    self._last_crossproc = {
                        "status": "unavailable",
                        "reason": "standin_producer_exited",
                        "exit": producer_proc.returncode,
                        "obs_producer": False,
                    }
                    return self.snapshot()

            try:
                completed = subprocess.run(
                    [str(consumer), "--out", str(out_dir)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                self._last_crossproc = {
                    "status": "unavailable",
                    "reason": "consumer_exec_failed",
                    "detail": str(exc),
                    "obs_producer": False,
                }
                return self.snapshot()
        finally:
            if producer_proc is not None and producer_proc.poll() is None:
                producer_proc.terminate()
                try:
                    producer_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    producer_proc.kill()

        json_path = out_dir / "s4p-crossproc.json"
        raw_path = out_dir / "s4p-crossproc.bgra8"
        if not json_path.is_file():
            self._last_crossproc = {
                "status": "unavailable",
                "reason": "consumer_json_missing",
                "exit": completed.returncode,
                "stderr": (completed.stderr or "")[:500],
                "obs_producer": False,
            }
            return self.snapshot()

        try:
            report = json.loads(json_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            self._last_crossproc = {
                "status": "unavailable",
                "reason": "consumer_json_invalid",
                "detail": str(exc),
                "obs_producer": False,
            }
            return self.snapshot()

        report = dict(report)
        report["exit"] = completed.returncode
        report["obs_producer"] = bool(mark_obs_live)
        report["standin_producer"] = bool(start_standin_producer)
        self._last_crossproc = report

        if report.get("status") != "pass":
            return self.snapshot()
        if require_marker and report.get("marker_ok") is not True:
            return self.snapshot()

        try:
            pixels = raw_path.read_bytes()
        except OSError as exc:
            self._last_crossproc = {
                **report,
                "status": "unavailable",
                "reason": "consumer_raw_missing",
                "detail": str(exc),
            }
            return self.snapshot()

        w = int(report.get("width") or width)
        h = int(report.get("height") or height)
        expect = w * h * 4
        if len(pixels) != expect:
            self._last_crossproc = {
                **report,
                "status": "unavailable",
                "reason": "consumer_raw_size_mismatch",
                "bytes": len(pixels),
                "expect": expect,
            }
            return self.snapshot()

        handle_raw = report.get("gpu_handle_key")
        if not isinstance(handle_raw, int) or handle_raw <= 0:
            # JSON may decode large ints fine; also accept numeric strings.
            try:
                handle_raw = int(handle_raw)
            except (TypeError, ValueError):
                handle_raw = 0
        if handle_raw <= 0:
            self._handle_seq += 1
            handle_key = self._handle_seq
        else:
            handle_key = handle_raw

        self.clear()
        source = SOURCE_OBS if mark_obs_live else SOURCE_CROSSPROC
        self._gate.publish(
            handle_key=handle_key,
            session_token=session_token,
            width=w,
            height=h,
            format_code=FORMAT_BGRA8_UNORM,
            source=source,
        )
        self._gate.bind_consumer(session_token=session_token, handle_key=handle_key)
        self._pixels = pixels
        self._pixel_width = w
        self._pixel_height = h
        if mark_obs_live:
            self._obs_producer_live = True
        return self.snapshot()


__all__ = ["UiTexturePath", "ProtocolError"]