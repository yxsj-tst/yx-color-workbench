"""UI-S5 shared texture adapter: S4T gate + optional local DXGI probe. No OBS producer."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

from yx_cwb_s4.header import FORMAT_BGRA8_UNORM
from yx_cwb_s4t import (
    SOURCE_LOCAL_DXGI,
    SOURCE_MOCK,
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


class UiTexturePath:
    """In-process texture gate + local DXGI roundtrip runner for C region."""

    def __init__(
        self,
        gate: SharedTextureGate | None = None,
        *,
        probe_exe: Path | None = None,
    ) -> None:
        self._gate = gate if gate is not None else SharedTextureGate()
        self._probe_exe = probe_exe if probe_exe is not None else _default_probe_exe()
        self._last_probe: dict | None = None
        self._pixels: bytes | None = None
        self._pixel_width = 0
        self._pixel_height = 0
        self._handle_seq = 0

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
    def pixels_bgra8(self) -> tuple[bytes, int, int] | None:
        if self._pixels is None or self._pixel_width <= 0 or self._pixel_height <= 0:
            return None
        return self._pixels, self._pixel_width, self._pixel_height

    def snapshot(self) -> dict:
        avail = self._gate.availability()
        return {
            **avail,
            "gate_wired": True,
            "local_dxgi_ok": self.local_dxgi_ok,
            "has_pixels": self.pixels_bgra8 is not None,
            "obs_producer": False,
            "last_probe": None if self._last_probe is None else dict(self._last_probe),
        }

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


__all__ = ["UiTexturePath", "ProtocolError"]
