#!/usr/bin/env python3
"""Independently verify fixed linear RGB primary-conversion vectors."""

from __future__ import annotations

import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VECTORS_PATH = ROOT / "tests" / "reference" / "working-domain-vectors.json"


def inverse3(m: list[list[float]]) -> list[list[float]]:
    rows = [row[:] + [1.0 if i == j else 0.0 for j in range(3)] for i, row in enumerate(m)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda row: abs(rows[row][col]))
        if abs(rows[pivot][col]) < 1e-15:
            raise ValueError("singular_matrix")
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = rows[col][col]
        rows[col] = [value / scale for value in rows[col]]
        for row in range(3):
            if row == col:
                continue
            factor = rows[row][col]
            rows[row] = [a - factor * b for a, b in zip(rows[row], rows[col])]
    return [row[3:] for row in rows]


def multiply(a: list[list[float]], b: list[list[float]]) -> list[list[float]]:
    columns = len(b[0])
    return [
        [sum(a[row][k] * b[k][col] for k in range(len(b))) for col in range(columns)]
        for row in range(len(a))
    ]


def apply(m: list[list[float]], rgb: list[float]) -> list[float]:
    return [sum(m[row][col] * rgb[col] for col in range(3)) for row in range(3)]


def transpose(m: list[list[float]]) -> list[list[float]]:
    return [[m[row][col] for row in range(3)] for col in range(3)]


def rgb_to_xyz(primaries: list[list[float]], white: list[float]) -> list[list[float]]:
    columns = transpose([[x / y, 1.0, (1.0 - x - y) / y] for x, y in primaries])
    xw, yw = white
    white_xyz = [[xw / yw], [1.0], [(1.0 - xw - yw) / yw]]
    scales = [row[0] for row in multiply(inverse3(columns), white_xyz)]
    return [[columns[row][col] * scales[col] for col in range(3)] for row in range(3)]


def main() -> int:
    data = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    spaces = data["spaces"]
    working = spaces["BT.2020-D65"]
    target_inverse = inverse3(rgb_to_xyz(working["primaries_xy"], working["white_xy"]))
    matrix_limit = data["tolerances"]["matrix_max_abs"]
    vector_limit = data["tolerances"]["vector_max_abs"]
    results = []

    for name, space in spaces.items():
        derived = multiply(target_inverse, rgb_to_xyz(space["primaries_xy"], space["white_xy"]))
        expected = space["to_working_matrix"]
        error = max(abs(derived[r][c] - expected[r][c]) for r in range(3) for c in range(3))
        if error > matrix_limit:
            raise AssertionError(f"matrix {name}: max_abs={error:.17g} limit={matrix_limit:.17g}")
        results.append((f"matrix.{name}", error))

    for vector in data["vectors"]:
        matrix = spaces[vector["space"]]["to_working_matrix"]
        actual = apply(matrix, vector["input_rgb"])
        expected = vector["expected_working_rgb"]
        error = max(abs(a - e) for a, e in zip(actual, expected))
        if error > vector_limit:
            raise AssertionError(f"vector {vector['id']}: max_abs={error:.17g} limit={vector_limit:.17g}")
        if not all(math.isfinite(value) for value in actual):
            raise AssertionError(f"vector {vector['id']}: non_finite_output")
        results.append((vector["id"], error))

    excursion = next(v for v in data["vectors"] if v["id"] == "bt2020.identity.negative_superrange")
    if apply(working["to_working_matrix"], excursion["input_rgb"]) != excursion["input_rgb"]:
        raise AssertionError("identity_excursion_was_clamped_or_changed")

    worst_id, worst_error = max(results, key=lambda result: result[1])
    print(f"working_domain_vectors: count={len(data['vectors'])}, passed={len(data['vectors'])}, failed=0")
    print(f"matrix_checks: count={len(spaces)}, passed={len(spaces)}, failed=0")
    print(f"max_abs_error={worst_error:.17g}")
    print(f"max_error_case={worst_id}")
    print("clamp_policy_check: negative_and_superrange_preserved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
