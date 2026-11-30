#!/usr/bin/env python3
"""Generate original synthetic A/B review charts without third-party assets."""

from __future__ import annotations

import argparse
import binascii
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib

from verify_method_b_anchor_profile import pipeline as hard_pipeline
from verify_method_b_gamut_soft_a5 import pipeline as soft_pipeline


ROOT = Path(__file__).resolve().parents[1]
PROFILE_PATH = ROOT / "tests" / "reference" / "method-b-gamut-soft-a5-v0.json"
DEFAULT_OUTPUT = ROOT / "review" / "generated" / "synthetic-v0"
LOGICAL_WIDTH = 240
LOGICAL_HEIGHT = 135
OUTPUT_SCALE = 4


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    checksum = binascii.crc32(kind)
    checksum = binascii.crc32(payload, checksum) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)


def write_rgb_png(path: Path, width: int, height: int, rows: list[bytes]) -> None:
    if len(rows) != height or any(len(row) != width * 3 for row in rows):
        raise ValueError("invalid_rgb_rows")
    raw = b"".join(b"\x00" + row for row in rows)
    payload = (
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(raw, 9))
        + png_chunk(b"IEND", b"")
    )
    path.write_bytes(payload)


def hsv_to_rgb(hue: float, saturation: float, value: float) -> list[float]:
    hue = hue % 1.0
    sector = int(hue * 6.0)
    fraction = hue * 6.0 - sector
    low = value * (1.0 - saturation)
    falling = value * (1.0 - fraction * saturation)
    rising = value * (1.0 - (1.0 - fraction) * saturation)
    return [
        (value, rising, low),
        (falling, value, low),
        (low, value, rising),
        (low, falling, value),
        (rising, low, value),
        (value, low, falling),
    ][sector % 6]


def chart_hue_value(x_value: float, y_value: float) -> list[float]:
    return hsv_to_rgb(x_value, 0.95, 0.15 + 0.85 * (1.0 - y_value))


def chart_hue_saturation(x_value: float, y_value: float) -> list[float]:
    return hsv_to_rgb(x_value, y_value, 0.75)


PATCHES = (
    (0.0, 0.0, 0.0), (0.18, 0.18, 0.18), (0.35, 0.35, 0.35), (0.50, 0.50, 0.50),
    (0.75, 0.75, 0.75), (1.0, 1.0, 1.0), (1.1, 1.1, 1.1), (0.45, 0.25, 0.25),
    (0.55, 0.34, 0.27), (0.65, 0.42, 0.30), (0.70, 0.50, 0.38), (0.85, 0.66, 0.52),
    (1.0, 0.10, 0.05), (0.90, 0.30, 0.05), (0.75, 0.55, 0.05), (0.75, 0.75, 0.05),
    (0.30, 0.75, 0.05), (0.05, 0.75, 0.20), (0.05, 0.75, 0.75), (0.05, 0.35, 0.90),
    (0.10, 0.10, 1.0), (0.40, 0.05, 0.90), (0.75, 0.05, 0.75), (0.95, 0.10, 0.40),
)


def chart_patches(x_value: float, y_value: float) -> list[float]:
    columns = 6
    rows = 4
    column = min(columns - 1, int(x_value * columns))
    row = min(rows - 1, int(y_value * rows))
    return list(PATCHES[row * columns + column])


CHARTS = {
    "hue-value": chart_hue_value,
    "hue-saturation": chart_hue_saturation,
    "patches": chart_patches,
}


def quantize(signal: list[float]) -> bytes:
    return bytes(round(min(1.0, max(0.0, value)) * 255.0) for value in signal)


def render_logical(chart, pipeline, profile: dict) -> list[list[bytes]]:
    rows: list[list[bytes]] = []
    for y_index in range(LOGICAL_HEIGHT):
        y_value = y_index / (LOGICAL_HEIGHT - 1)
        row: list[bytes] = []
        for x_index in range(LOGICAL_WIDTH):
            x_value = x_index / (LOGICAL_WIDTH - 1)
            hlg_rgb = chart(x_value, y_value)
            row.append(quantize(pipeline(hlg_rgb, profile)["sdr_signal"]))
        rows.append(row)
    return rows


def scale_rows(rows: list[list[bytes]], scale: int) -> list[bytes]:
    output: list[bytes] = []
    for row in rows:
        scaled_row = b"".join(pixel * scale for pixel in row)
        output.extend([scaled_row] * scale)
    return output


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--blind-seed", default="yx-appearance-synthetic-v0")
    args = parser.parse_args()

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    a_is_hard = hashlib.sha256(args.blind_seed.encode("utf-8")).digest()[0] % 2 == 0
    candidates = {
        "a": ("gamut-hard/v0", hard_pipeline if a_is_hard else soft_pipeline),
        "b": ("gamut-soft-a5/v0", soft_pipeline if a_is_hard else hard_pipeline),
    }
    if not a_is_hard:
        candidates = {
            "a": ("gamut-soft-a5/v0", soft_pipeline),
            "b": ("gamut-hard/v0", hard_pipeline),
        }

    assets = []
    width = LOGICAL_WIDTH * OUTPUT_SCALE
    height = LOGICAL_HEIGHT * OUTPUT_SCALE
    for chart_id, chart in CHARTS.items():
        for label, (_, pipeline) in candidates.items():
            path = output / f"{chart_id}-candidate-{label}.png"
            logical = render_logical(chart, pipeline, profile)
            write_rgb_png(path, width, height, scale_rows(logical, OUTPUT_SCALE))
            assets.append({
                "chart_id": chart_id,
                "candidate": label.upper(),
                "path": path.name,
                "sha256": sha256(path),
            })

    manifest = {
        "schema": "yx-color-workbench.synthetic-appearance-assets.v0",
        "status": "synthetic_relative_comparison_not_final_appearance_evidence",
        "dimensions": [width, height],
        "logical_dimensions": [LOGICAL_WIDTH, LOGICAL_HEIGHT],
        "encoding": "8-bit full-range RGB PNG containing inverse-BT.1886 signal values",
        "viewer_warning": "PNG viewer colour management and display calibration are not controlled",
        "input_domain": {
            "coloured_hlg_signal": "0_to_1",
            "neutral_superwhite_signal": 1.1,
            "limit_reason": "saturated_coloured_superwhite_at_target_peak_is_outside_gamut-hard-v0_defined_domain"
        },
        "charts": list(CHARTS),
        "assets": assets,
    }
    (output / "asset-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    key = {
        "schema": "yx-color-workbench.appearance-blind-key.v0",
        "hold_until_scoring_complete": True,
        "candidate_A": candidates["a"][0],
        "candidate_B": candidates["b"][0],
        "blind_seed_sha256": hashlib.sha256(args.blind_seed.encode("utf-8")).hexdigest(),
    }
    (output / "blind-key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    print(f"synthetic_review_charts: charts={len(CHARTS)}, candidates=2, png_files={len(assets)}")
    print(f"output_dimensions={width}x{height}")
    print(f"output_directory={output}")
    print("review_status=relative_synthetic_only_not_final_appearance_approval")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

