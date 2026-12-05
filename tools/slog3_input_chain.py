"""S-Log3 → working-domain scene-linear input chain (orchestrates existing stages only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from slog3_normalize import apply_primary_matrix, normalize_slog3_v01

POLICY_ID = "slog3-input-chain/v0.1"
DEFAULT_PRIMARY_SPACE = "S-Gamut3-D65"
WORKING_DOMAIN_POLICY = "linear-primary-conversion/v1"
SLOG3_POLICY = "slog3-normalize/v0.1"


def default_working_domain_vectors_path() -> Path:
    return (
        Path(__file__).resolve().parents[1]
        / "tests"
        / "reference"
        / "working-domain-vectors.json"
    )


def load_to_working_matrix(
    primary_space: str = DEFAULT_PRIMARY_SPACE,
    vectors_path: Path | str | None = None,
) -> list[list[float]]:
    path = (
        Path(vectors_path)
        if vectors_path is not None
        else default_working_domain_vectors_path()
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    spaces = data.get("spaces", {})
    if primary_space not in spaces:
        raise ValueError("unknown_primary_space")
    return spaces[primary_space]["to_working_matrix"]


def run_slog3_input_chain_v01(
    slog3_rgb: list[float],
    *,
    primary_space: str = DEFAULT_PRIMARY_SPACE,
    working_domain_vectors_path: Path | str | None = None,
) -> dict[str, Any]:
    """slog3-normalize → S-Gamut3 / S-Gamut3.Cine to_working_matrix."""
    stage = normalize_slog3_v01(slog3_rgb)
    matrix = load_to_working_matrix(primary_space, working_domain_vectors_path)
    working_rgb = apply_primary_matrix(matrix, stage["scene_linear_rgb"])
    return {
        "policy": POLICY_ID,
        "primary_space": primary_space,
        "slog3_rgb": list(stage["slog3_rgb"]),
        "slog3_rgb_used": stage["slog3_rgb_used"],
        "scene_linear_rgb": stage["scene_linear_rgb"],
        "clipped_flag": stage["clipped_flag"],
        "working_rgb": working_rgb,
        "substage_policies": {
            "slog3_normalize": SLOG3_POLICY,
            "working_domain_primary": WORKING_DOMAIN_POLICY,
        },
    }
