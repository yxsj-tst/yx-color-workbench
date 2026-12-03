"""Frozen OBS named-key constants for S2. Not a competitor keymap."""

from __future__ import annotations

# Product-owned keys only. Values are written by a later OBS adapter PR.
NAMED_KEYS = (
    "yx_cwb.enable",
    "yx_cwb.revision",
    "yx_cwb.grade_state_sha256",
    "yx_cwb.status_summary",
)

FORBIDDEN_SUBSTRINGS = (
    "jyys",
    "hostcontrol",
    "huesector",
    "split_tone",
    "split-tone",
)
