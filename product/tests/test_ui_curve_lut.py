"""Curve editor and .cube import tests. Offscreen Qt; no OBS."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

os.environ["YX_CWB_UI_OFFSCREEN"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.app import create_app, create_main_window  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.curve_editor import CurveEditor, CurvePanel, clamp_points  # noqa: E402
from yx_cwb_ui.grade_lut import read_cube  # noqa: E402
from yx_cwb_ui.grade_render import preview_scale, qimage_to_array  # noqa: E402


def _identity_cube(path: Path, size: int = 2) -> Path:
    lines = [f"LUT_3D_SIZE {size}"]
    scale = size - 1
    for blue in range(size):
        for green in range(size):
            for red in range(size):
                lines.append(f"{red/scale:.6f} {green/scale:.6f} {blue/scale:.6f}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class CurveEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_curve_lut"])

    def test_clamp_points_sorts_and_pins_endpoints(self):
        points = clamp_points([[0.7, 0.8], [0.2, 0.3], [0.5, 0.5]])
        xs = [point[0] for point in points]
        self.assertEqual(points[0][0], 0.0)
        self.assertEqual(points[-1][0], 1.0)
        self.assertEqual(xs, sorted(xs))

    def test_editor_roundtrip(self):
        editor = CurveEditor("master")
        editor.set_points([[0.0, 0.0], [0.5, 0.2], [1.0, 1.0]])
        self.assertEqual(editor.points(), [[0.0, 0.0], [0.5, 0.2], [1.0, 1.0]])

    def test_panel_emits_channel(self):
        panel = CurvePanel()
        received = []
        panel.curve_changed.connect(lambda channel, points: received.append((channel, points)))
        panel.editors["g"].points_changed.emit([[0.0, 0.0], [1.0, 0.8]])
        self.assertEqual(received[0][0], "g")
        self.assertEqual(received[0][1], [[0.0, 0.0], [1.0, 0.8]])


class CubeImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_cube"])

    def test_read_identity_cube(self):
        with tempfile.TemporaryDirectory() as directory:
            path = _identity_cube(Path(directory) / "id.cube", 2)
            cube = read_cube(path)
            self.assertEqual(cube["size"], 2)
            self.assertEqual(len(cube["data"]), 8)
            self.assertEqual(len(cube["sha256"]), 64)
            self.assertEqual(cube["name"], "id.cube")

    def test_read_rejects_bad_files(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            one_d = base / "1d.cube"
            one_d.write_text("LUT_1D_SIZE 2\n0 0 0\n1 1 1\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_cube(one_d)
            short = base / "short.cube"
            short.write_text("LUT_3D_SIZE 2\n0 0 0\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                read_cube(short)


class WindowCurveLutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_curve_lut_window"])

    def test_curve_editor_updates_bridge(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.curves.editors["master"].points_changed.emit(
            [[0.0, 0.0], [0.5, 0.2], [1.0, 1.0]]
        )
        state = window.bridge.grade_snapshot()["state"]
        self.assertEqual(state["schema"], "yx-color-workbench.grade-state.v15")
        self.assertEqual(state["curve"]["master"], [[0.0, 0.0], [0.5, 0.2], [1.0, 1.0]])

    def test_cube_import_sets_lut_reference_and_renders(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        with tempfile.TemporaryDirectory() as directory:
            path = _identity_cube(Path(directory) / "id.cube", 2)
            window.grade_preview.import_cube(path)
            state = window.bridge.grade_snapshot()["state"]
            self.assertTrue(state["lut"]["enabled"])
            self.assertEqual(state["lut"]["size"], 2)
            self.assertEqual(state["lut"]["name"], "id.cube")

            image_path = Path(directory) / "source.png"
            from yx_cwb_ui.grade_render import array_to_qimage

            grad = np.linspace(0, 1, 64 * 48 * 3).reshape(48, 64, 3)
            array_to_qimage(grad).save(str(image_path))
            window.grade_preview.load_image(image_path)
            window.grade_preview.render_now()
            self.assertIsNotNone(window.grade_preview.shown_image())
            shown = qimage_to_array(window.grade_preview.shown_image())
            raw = qimage_to_array(preview_scale(window.grade_preview.source, 720))
            self.assertLessEqual(float(np.abs(shown - raw).max()), 1.0 / 255.0 + 1e-9)


if __name__ == "__main__":
    unittest.main()
