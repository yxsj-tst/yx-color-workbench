"""Benchmark the CPU grade chain and LUT bakes used by the preview."""

from __future__ import annotations

import json
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "product"))

from yx_cwb_s2.grade_state import neutral_grade_state_v4  # noqa: E402
from yx_cwb_ui.grade_lut import bake_grade_lut  # noqa: E402
from yx_cwb_ui.grade_render import apply_grade_array  # noqa: E402

EVIDENCE = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S9-perf.json"


def _median(values: list[float]) -> float:
    return round(statistics.median(values), 3)


def main() -> int:
    rng = np.random.default_rng(7)
    pixels = rng.uniform(0.0, 1.0, size=(720, 1280, 3))
    state = neutral_grade_state_v4()
    state["primary"].update({"exposure_ev": 0.3, "contrast": 1.15, "saturation": 0.9})
    state["curve"]["master"] = [[0.0, 0.0], [0.3, 0.24], [0.7, 0.78], [1.0, 1.0]]

    apply_times = []
    for _ in range(7):
        started = time.perf_counter()
        apply_grade_array(pixels, state)
        apply_times.append((time.perf_counter() - started) * 1000.0)

    bake_times = {}
    for size in (33, 65):
        runs = []
        for _ in range(3):
            started = time.perf_counter()
            bake_grade_lut(state, size)
            runs.append((time.perf_counter() - started) * 1000.0)
        bake_times[str(size)] = _median(runs)

    report = {
        "schema": "yx-cwb.p7-ui-s9.perf.v1",
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "resolution": [720, 1280],
        "apply_grade_ms": _median(apply_times),
        "apply_grade_samples_ms": [round(value, 3) for value in apply_times],
        "bake_33_ms": bake_times["33"],
        "bake_65_ms": bake_times["65"],
    }
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
