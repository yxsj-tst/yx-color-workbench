"""OBS support matrix helpers for install planning."""

from __future__ import annotations

import re

from .protocol import ProtocolError, as_str, require

# First-slice matrix: majors evidenced in P4 isolation (not customer certification).
SUPPORTED_OBS_MAJORS: frozenset[int] = frozenset({30, 33})
_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def parse_obs_version(version: str) -> tuple[int, int, int]:
    text = as_str(version, label="obs_version")
    match = _VERSION_RE.match(text)
    require(match is not None, "obs_version must be major.minor.patch")
    assert match is not None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def obs_major(version: str) -> int:
    return parse_obs_version(version)[0]


def classify_obs_support(version: str) -> dict:
    major = obs_major(version)
    if major in SUPPORTED_OBS_MAJORS:
        return {"status": "supported", "major": major, "reason": "ok"}
    return {"status": "unsupported", "major": major, "reason": "obs_major_unsupported"}
