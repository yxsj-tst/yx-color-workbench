"""把 S2 调色链烘焙成 3D LUT，并用三线性采样加速预览/导出。

LUT 只是同一条 apply_grade_array 链在规则格点上的采样；测试用随机像素对比
直接计算与 LUT 采样，误差随网格增大而收敛。OBS GPU 路径以后复用同一份数据。
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from yx_cwb_s2.grade_state import content_hash, validate_grade_state

from .grade_render import apply_grade_array

GRID_SIZES = (17, 33, 65)
DEFAULT_GRID = 33


def bake_grade_lut(state: dict, size: int = DEFAULT_GRID, lut=None) -> np.ndarray:
    """Bake one validated grade into (size, size, size, 3) float32, R fastest."""
    if size not in GRID_SIZES:
        raise ValueError(f"grid size must be one of {GRID_SIZES}")
    validate_grade_state(state)
    axis = np.linspace(0.0, 1.0, size, dtype=np.float64)
    red, green, blue = np.meshgrid(axis, axis, axis, indexing="ij")
    lattice = np.stack([red, green, blue], axis=-1).reshape(-1, 3)
    graded = apply_grade_array(lattice.reshape(-1, 1, 3), state, lut).reshape(-1, 3)
    return np.clip(graded, 0.0, 1.0).astype(np.float32).reshape(size, size, size, 3)


def sample_grade_lut(lut: np.ndarray, rgb: np.ndarray) -> np.ndarray:
    """Trilinear sample of a baked LUT for an (h, w, 3) float image."""
    data = np.asarray(lut, dtype=np.float64)
    if data.ndim != 4 or data.shape[3] != 3 or data.shape[0] != data.shape[1] or data.shape[1] != data.shape[2]:
        raise ValueError("lut must have shape (n, n, n, 3)")
    size = data.shape[0]
    values = np.asarray(rgb, dtype=np.float64)
    if values.ndim != 3 or values.shape[2] != 3:
        raise ValueError("rgb must have shape (h, w, 3)")
    if not np.isfinite(values).all():
        raise ValueError("rgb must be finite")
    scaled = np.clip(values, 0.0, 1.0) * (size - 1)
    lower = np.floor(scaled).astype(np.int64)
    upper = np.minimum(lower + 1, size - 1)
    fraction = scaled - lower
    r0, g0, b0 = lower[..., 0], lower[..., 1], lower[..., 2]
    r1, g1, b1 = upper[..., 0], upper[..., 1], upper[..., 2]
    fr = fraction[..., 0:1]
    fg = fraction[..., 1:2]
    fb = fraction[..., 2:3]
    c000 = data[r0, g0, b0]
    c100 = data[r1, g0, b0]
    c010 = data[r0, g1, b0]
    c110 = data[r1, g1, b0]
    c001 = data[r0, g0, b1]
    c101 = data[r1, g0, b1]
    c011 = data[r0, g1, b1]
    c111 = data[r1, g1, b1]
    c00 = c000 * (1.0 - fr) + c100 * fr
    c10 = c010 * (1.0 - fr) + c110 * fr
    c01 = c001 * (1.0 - fr) + c101 * fr
    c11 = c011 * (1.0 - fr) + c111 * fr
    c0 = c00 * (1.0 - fg) + c10 * fg
    c1 = c01 * (1.0 - fg) + c11 * fg
    return c0 * (1.0 - fb) + c1 * fb


def lut_cache_key(state: dict, size: int) -> tuple[str, int]:
    validate_grade_state(state)
    return content_hash(state), int(size)


def write_cube(lut: np.ndarray, path: str | Path, title: str | None = None) -> Path:
    """Write a standard .cube (blue slowest, red fastest) for OBS or other tools."""
    data = np.asarray(lut, dtype=np.float64)
    if data.ndim != 4 or data.shape[3] != 3:
        raise ValueError("lut must have shape (n, n, n, 3)")
    size = data.shape[0]
    lines: list[str] = []
    if title:
        safe = str(title).replace('"', "'")
        lines.append(f'TITLE "{safe}"')
    lines.append(f"LUT_3D_SIZE {size}")
    lines.append("DOMAIN_MIN 0.0 0.0 0.0")
    lines.append("DOMAIN_MAX 1.0 1.0 1.0")
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                value = data[red, green, blue]
                lines.append(f"{value[0]:.6f} {value[1]:.6f} {value[2]:.6f}")
    target = Path(path)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def lut_error(state: dict, pixels: np.ndarray, size: int = DEFAULT_GRID, lut=None) -> float:
    """Max abs difference between direct chain and baked-LUT sampling."""
    direct = apply_grade_array(pixels, state, lut)
    sampled = sample_grade_lut(bake_grade_lut(state, size, lut), pixels)
    return float(np.abs(direct - sampled).max())


__all__ = [
    "DEFAULT_GRID",
    "GRID_SIZES",
    "bake_grade_lut",
    "lut_cache_key",
    "lut_error",
    "sample_grade_lut",
    "write_cube",
]
