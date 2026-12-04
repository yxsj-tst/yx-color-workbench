"""Acceptance-layer packages that must exist for engineering-ready export."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .protocol import ProtocolError, require

# A1 inventory covers S1–S6 only; A3 also requires the acceptance packs themselves.
ACCEPTANCE_PACKAGES: tuple[str, ...] = (
    "yx_cwb_a1",
    "yx_cwb_a2",
    "yx_cwb_a3",
)


def build_acceptance_inventory(repo_root: Path) -> dict[str, str]:
    require(isinstance(repo_root, Path), "repo_root must be Path")
    product = repo_root / "product"
    require(product.is_dir(), "product/ missing")
    inventory: dict[str, str] = {}
    for package in ACCEPTANCE_PACKAGES:
        root = product / package
        if not root.is_dir():
            raise ProtocolError(f"missing acceptance package {package}")
        files = sorted(p for p in root.rglob("*.py") if p.is_file())
        if not files:
            raise ProtocolError(f"empty acceptance package {package}")
        for path in files:
            rel = str(path.relative_to(repo_root)).replace("\\", "/")
            inventory[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return inventory
