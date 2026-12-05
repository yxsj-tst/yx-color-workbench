#!/usr/bin/env python3
"""Verify synthetic CPU stage-trace registry integrity and edge policy samples."""

from __future__ import annotations

import json
from pathlib import Path

from stage_trace import (
    POLICY_ID,
    load_stage_trace_registry,
    validate_registry,
    validate_stage_edge,
)


ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "tests" / "reference" / "stage-trace-v0.1.json"


def verify_path_stage_ids(registry: dict) -> None:
    stages = {stage["id"] for stage in registry["stages"]}
    for path in registry.get("paths", []):
        for stage_id in path.get("stage_ids", []):
            if stage_id not in stages:
                raise AssertionError(f"path_unknown_stage:{path['id']}:{stage_id}")


def verify_parallel_outputs(registry: dict) -> None:
    stages = {stage["id"] for stage in registry["stages"]}
    for item in registry.get("parallel_outputs", []):
        from_stage = item["from_stage"]
        if from_stage not in stages:
            raise AssertionError(f"parallel_unknown_from:{item['id']}")
        for to_stage in item["to_stages"]:
            if to_stage not in stages:
                raise AssertionError(f"parallel_unknown_to:{item['id']}:{to_stage}")
            validate_stage_edge(registry, from_stage, to_stage)


def verify_edge_samples(registry: dict) -> tuple[int, int]:
    samples = registry.get("edge_check_samples", {})
    legal = samples.get("legal", [])
    illegal = samples.get("illegal", [])

    for sample in legal:
        validate_stage_edge(registry, sample["from"], sample["to"])

    for sample in illegal:
        try:
            validate_stage_edge(registry, sample["from"], sample["to"])
        except ValueError as exc:
            if str(exc) != sample["expected_error"]:
                raise AssertionError(
                    f"{sample['id']}: expected {sample['expected_error']} got {exc}"
                )
        else:
            raise AssertionError(f"{sample['id']}: expected ValueError")

    return len(legal), len(illegal)


def main() -> int:
    registry = load_stage_trace_registry(REGISTRY_PATH)
    validate_registry(registry)
    verify_path_stage_ids(registry)
    verify_parallel_outputs(registry)
    legal_count, illegal_count = verify_edge_samples(registry)

    stage_count = len(registry["stages"])
    edge_count = len(registry["edges"])
    forbidden_count = len(registry.get("forbidden_edges", []))
    path_count = len(registry.get("paths", []))

    print(f"stage_trace_registry: stages={stage_count}, edges={edge_count}, forbidden_edges={forbidden_count}")
    print(f"stage_trace_paths: count={path_count}")
    print(f"legal_edge_samples={legal_count}")
    print(f"illegal_edge_rejections={illegal_count}")
    print(
        "stage_status=synthetic_cpu_stage_trace_registry_not_p2_gate_not_hardware"
    )
    print(f"policy={POLICY_ID}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())