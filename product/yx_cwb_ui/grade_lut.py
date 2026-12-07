"""把 S2 调色链烘焙成 3D LUT，并用三线性采样加速预览/导出。

LUT 只是同一条 apply_grade_array 链在规则格点上的采样；测试用随机像素对比
直接计算与 LUT 采样，误差随网格增大而收敛。OBS GPU 路径以后复用同一份数据。
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import numpy as np

from yx_cwb_s2.grade_state import content_hash, validate_grade_state

from .grade_render import apply_grade_array

GRID_SIZES = (17, 33, 65)
DEFAULT_GRID = 33


def _adjustment_active(layer: dict) -> bool:
    adjust = layer.get("adjust", {})
    return (
        abs(float(adjust.get("exposure_ev", 0.0))) > 1e-9
        or abs(float(adjust.get("saturation", 1.0)) - 1.0) > 1e-9
        or abs(float(adjust.get("hue_shift", 0.0))) > 1e-9
    )


def _layer_spatial(layer: dict) -> bool:
    return (
        bool(layer.get("enabled"))
        and bool(layer.get("window", {}).get("enabled"))
        and _adjustment_active(layer)
    )


def _has_window(state: dict) -> bool:
    for layer in state.get("secondaries", []):
        if _layer_spatial(layer):
            return True
    graph = state.get("graph", {})
    if not graph.get("enabled"):
        return False
    for node in graph.get("nodes", []):
        if not node.get("enabled"):
            continue
        layer = node.get("grade", {}).get("secondary")
        if layer and _layer_spatial(layer):
            return True
    return False


def bake_grade_lut(state: dict, size: int = DEFAULT_GRID, lut=None, style_lut=None) -> np.ndarray:
    """Bake one validated grade into (size, size, size, 3) float32, R fastest."""
    if size not in GRID_SIZES:
        raise ValueError(f"grid size must be one of {GRID_SIZES}")
    validate_grade_state(state)
    if _has_window(state):
        raise ValueError("3D LUT 无法表示窗口/遮罩；请先关闭二级窗口或节点二级窗口")
    axis = np.linspace(0.0, 1.0, size, dtype=np.float64)
    red, green, blue = np.meshgrid(axis, axis, axis, indexing="ij")
    lattice = np.stack([red, green, blue], axis=-1).reshape(-1, 3)
    graded = apply_grade_array(lattice.reshape(-1, 1, 3), state, lut, style_lut).reshape(-1, 3)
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


def read_cube(path: str | Path) -> dict:
    """Parse a 3D .cube file into {"size","data","title","sha256","name"}.

    Data is ordered red-fastest.  Only 3D LUTs are supported; sizes 2..129 are
    accepted and DOMAIN_MIN/MAX are normalised into 0..1.
    """
    source = Path(path)
    raw = source.read_bytes()
    lines = raw.decode("utf-8", errors="replace").splitlines()
    title = ""
    size = None
    domain_min = (0.0, 0.0, 0.0)
    domain_max = (1.0, 1.0, 1.0)
    data: list[tuple[float, float, float]] = []
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        upper = line.upper()
        if upper.startswith("TITLE"):
            title = line[5:].strip().strip('"')
            continue
        if upper.startswith("LUT_3D_SIZE"):
            size = int(line.split()[1])
            continue
        if upper.startswith("LUT_1D_SIZE"):
            raise ValueError("只支持 3D LUT，不支持 1D .cube")
        if upper.startswith("DOMAIN_MIN"):
            domain_min = tuple(float(value) for value in line.split()[1:4])
            continue
        if upper.startswith("DOMAIN_MAX"):
            domain_max = tuple(float(value) for value in line.split()[1:4])
            continue
        if upper.startswith("LUT_3D_INPUT_RANGE"):
            continue
        parts = line.split()
        if len(parts) == 3:
            data.append((float(parts[0]), float(parts[1]), float(parts[2])))
    if size is None:
        raise ValueError("缺少 LUT_3D_SIZE")
    if not 2 <= size <= 129:
        raise ValueError("LUT 尺寸超出 2..129")
    if len(data) != size**3:
        raise ValueError(f"LUT 数据行数与尺寸不符：{len(data)} != {size}**3")
    span = tuple(domain_max[i] - domain_min[i] for i in range(3))
    if any(value <= 0.0 for value in span):
        raise ValueError("DOMAIN_MAX 必须大于 DOMAIN_MIN")
    normalised = []
    for triple in data:
        values = tuple((triple[i] - domain_min[i]) / span[i] for i in range(3))
        if any(value < -1e-6 or value > 1.0 + 1e-6 for value in values):
            raise ValueError("LUT 数值超出归一化 0..1")
        normalised.append(tuple(min(1.0, max(0.0, value)) for value in values))
    return {
        "size": size,
        "data": normalised,
        "title": title or source.stem,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "name": source.name,
    }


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
    "read_cube",
    "sample_grade_lut",
    "write_cube",
]
