"""Synthetic CPU stage-trace registry loader and edge validation (metadata only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

POLICY_ID = "stage-trace/v0.1"

VALID_ROLES = frozenset(
    {
        "input_range",
        "transfer",
        "primary",
        "tone_map",
        "gamut",
        "output_quant",
        "look",
        "other",
    }
)

VALID_STATUSES = frozenset(
    {
        "active_synthetic",
        "active_synthetic_look_identity",
        "blocked_no_hardware",
        "not_applicable",
    }
)

REQUIRED_STAGE_KEYS = frozenset(
    {"id", "policy", "role", "in_domain", "out_domain", "status"}
)


def load_stage_trace_registry(path: Path | str) -> dict[str, Any]:
    """Load JSON registry and run structural validation."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_registry(data)
    return data


def _stage_index(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {stage["id"]: stage for stage in registry["stages"]}


def validate_stage(stage: dict[str, Any], *, seen_ids: set[str] | None = None) -> None:
    if not isinstance(stage, dict):
        raise ValueError("invalid_stage_object")
    missing = REQUIRED_STAGE_KEYS - stage.keys()
    if missing:
        raise ValueError(f"missing_stage_fields:{','.join(sorted(missing))}")
    stage_id = stage["id"]
    if not isinstance(stage_id, str) or not stage_id:
        raise ValueError("invalid_stage_id")
    if seen_ids is not None:
        if stage_id in seen_ids:
            raise ValueError(f"duplicate_stage_id:{stage_id}")
        seen_ids.add(stage_id)
    if stage["role"] not in VALID_ROLES:
        raise ValueError(f"invalid_stage_role:{stage_id}")
    if stage["status"] not in VALID_STATUSES:
        raise ValueError(f"invalid_stage_status:{stage_id}")
    for field in ("policy", "in_domain", "out_domain"):
        value = stage[field]
        if not isinstance(value, str) or not value:
            raise ValueError(f"invalid_stage_field:{stage_id}:{field}")


def validate_declared_edge(registry: dict[str, Any], edge: dict[str, Any]) -> None:
    if "from" not in edge or "to" not in edge:
        raise ValueError("invalid_edge_object")
    stages = _stage_index(registry)
    from_id = edge["from"]
    to_id = edge["to"]
    if from_id not in stages:
        raise ValueError(f"unknown_stage_from:{from_id}")
    if to_id not in stages:
        raise ValueError(f"unknown_stage_to:{to_id}")


def validate_registry(registry: dict[str, Any]) -> None:
    if registry.get("policy") != POLICY_ID:
        raise ValueError("invalid_registry_policy")
    stages = registry.get("stages")
    if not isinstance(stages, list) or not stages:
        raise ValueError("invalid_stages_list")
    seen: set[str] = set()
    for stage in stages:
        validate_stage(stage, seen_ids=seen)
    edges = registry.get("edges")
    if not isinstance(edges, list):
        raise ValueError("invalid_edges_list")
    for edge in edges:
        validate_declared_edge(registry, edge)
    forbidden = registry.get("forbidden_edges", [])
    if not isinstance(forbidden, list):
        raise ValueError("invalid_forbidden_edges_list")
    for item in forbidden:
        if not isinstance(item, dict) or "from" not in item or "to" not in item:
            raise ValueError("invalid_forbidden_edge_object")
        validate_declared_edge(registry, item)


def forbidden_edge_pairs(registry: dict[str, Any]) -> set[tuple[str, str]]:
    return {(item["from"], item["to"]) for item in registry.get("forbidden_edges", [])}


def declared_edge_pairs(registry: dict[str, Any]) -> set[tuple[str, str]]:
    return {(edge["from"], edge["to"]) for edge in registry["edges"]}


def validate_stage_edge(registry: dict[str, Any], from_id: str, to_id: str) -> None:
    """Reject unknown endpoints, forbidden edges, and edges not declared in the registry."""
    stages = _stage_index(registry)
    if from_id not in stages:
        raise ValueError(f"unknown_stage_from:{from_id}")
    if to_id not in stages:
        raise ValueError(f"unknown_stage_to:{to_id}")
    pair = (from_id, to_id)
    if pair in forbidden_edge_pairs(registry):
        raise ValueError("forbidden_stage_edge")
    if pair not in declared_edge_pairs(registry):
        raise ValueError("undeclared_stage_edge")