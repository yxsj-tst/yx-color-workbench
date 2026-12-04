"""§2.2 engineering evaluators. No OBS/GPU; filesystem read-only."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .catalog import FORBIDDEN_TREE_PREFIXES, REQUIRED_PRODUCT_PACKAGES
from .protocol import ProtocolError, as_bool, as_str, require


def _norm(path: str) -> str:
    return path.replace("\\", "/")


def scan_forbidden_paths(paths: list[str]) -> list[str]:
    require(isinstance(paths, list), "paths must be list")
    hits: list[str] = []
    for raw in paths:
        text = _norm(as_str(raw, label="path"))
        folded = text.lower()
        for prefix in FORBIDDEN_TREE_PREFIXES:
            needle = prefix.lower()
            if folded == needle.rstrip("/") or folded.startswith(needle):
                hits.append(text)
                break
    return sorted(set(hits))

def build_product_inventory(repo_root: Path) -> dict[str, str]:
    require(isinstance(repo_root, Path), "repo_root must be Path")
    product = repo_root / "product"
    require(product.is_dir(), "product/ missing")
    inventory: dict[str, str] = {}
    for package in REQUIRED_PRODUCT_PACKAGES:
        root = product / package
        require(root.is_dir(), f"missing package {package}")
        files = sorted(p for p in root.rglob("*.py") if p.is_file())
        require(len(files) >= 1, f"empty package {package}")
        for path in files:
            rel = _norm(str(path.relative_to(repo_root)))
            inventory[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return inventory


def evaluate_engineering(
    *,
    tracked_paths: list[str],
    repo_root: Path | None,
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    release_sha: str,
) -> dict:
    """Return per-item §2.2 results. Does not imply §2.1 or customer install."""
    as_str(release_sha, label="release_sha")
    require(len(release_sha) >= 7, "release_sha too short")
    portable = as_bool(portable_ci_ok, label="portable_ci_ok")
    windows = as_bool(windows_ci_ok, label="windows_ci_ok")

    e01_ok = portable and windows
    forbidden = scan_forbidden_paths(tracked_paths)
    e02_ok = len(forbidden) == 0

    inventory: dict[str, str] = {}
    e03_ok = False
    e03_reason = "repo_root_required"
    if repo_root is not None:
        try:
            inventory = build_product_inventory(repo_root)
            e03_ok = len(inventory) >= len(REQUIRED_PRODUCT_PACKAGES)
            e03_reason = "ok" if e03_ok else "incomplete_inventory"
        except ProtocolError as error:
            e03_ok = False
            e03_reason = str(error)

    items = {
        "E01": {
            "result": "pass" if e01_ok else "fail",
            "reason": "ok" if e01_ok else "ci_not_green",
            "portable_ci_ok": portable,
            "windows_ci_ok": windows,
            "release_sha": release_sha,
        },
        "E02": {
            "result": "pass" if e02_ok else "fail",
            "reason": "ok" if e02_ok else "forbidden_paths_present",
            "hits": forbidden,
        },
        "E03": {
            "result": "pass" if e03_ok else "fail",
            "reason": e03_reason,
            "inventory_count": len(inventory),
            "inventory": inventory,
        },
    }
    return {
        "section": "2.2",
        "items": items,
        "all_pass": all(item["result"] == "pass" for item in items.values()),
    }
