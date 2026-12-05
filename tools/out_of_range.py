"""Per-stage out-of-range / invalid handling registry (synthetic CPU metadata + probe glue).

Loads tests/reference/out-of-range-v0.1.json and describes declared behaviors per
existing color stage. Does not invent color math; probes delegate to live stage APIs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

POLICY_ID = "out-of-range/v0.1"

VALID_BEHAVIORS = frozenset(
    {
        "reject_non_finite",
        "reject_negative",
        "reject_invalid_mode",
        "clip_gt1_flag",
        "preserve_superrange_linear",
        "preserve_narrow_excursion_flags",
        "passthrough_alpha",
    }
)

REQUIRED_STAGE_KEYS = frozenset({"stage_id", "policy", "behaviors", "probes"})


def default_registry_path() -> Path:
    return Path(__file__).resolve().parents[1] / "tests" / "reference" / "out-of-range-v0.1.json"


def validate_stage_entry(entry: dict[str, Any]) -> None:
    missing = REQUIRED_STAGE_KEYS - set(entry)
    if missing:
        raise ValueError(f"out_of_range_stage_missing_keys:{sorted(missing)}")
    for behavior in entry["behaviors"]:
        if behavior not in VALID_BEHAVIORS:
            raise ValueError(f"unknown_out_of_range_behavior:{behavior}")
    if not entry["probes"]:
        raise ValueError(f"out_of_range_stage_empty_probes:{entry['stage_id']}")
    for probe in entry["probes"]:
        if "id" not in probe or "probe_kind" not in probe:
            raise ValueError(f"out_of_range_probe_incomplete:{entry['stage_id']}")


def validate_registry(data: dict[str, Any]) -> None:
    if data.get("policy") != POLICY_ID:
        raise ValueError("out_of_range_policy_mismatch")
    stages = data.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ValueError("out_of_range_stages_missing")
    seen: set[str] = set()
    for entry in stages:
        if entry["stage_id"] in seen:
            raise ValueError(f"duplicate_out_of_range_stage:{entry['stage_id']}")
        seen.add(entry["stage_id"])
        validate_stage_entry(entry)


def load_out_of_range_registry(path: Path | str | None = None) -> dict[str, Any]:
    registry_path = Path(path) if path is not None else default_registry_path()
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    validate_registry(data)
    return data


def describe_out_of_range_registry(
    registry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    data = registry if registry is not None else load_out_of_range_registry()
    return {
        "policy": POLICY_ID,
        "stage_count": len(data["stages"]),
        "stages": [
            {
                "stage_id": entry["stage_id"],
                "policy": entry["policy"],
                "behaviors": list(entry["behaviors"]),
                "probe_count": len(entry["probes"]),
            }
            for entry in data["stages"]
        ],
        "honesty": data.get("honesty", {}),
        "note": "Registry cross-checks live stage APIs; not hardware or P2 Gate evidence.",
    }