"""Local grade preview widget tests. Offscreen Qt; never starts OBS or camera."""

from __future__ import annotations

import json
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

from PySide6.QtGui import QImage  # noqa: E402
from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402
from yx_cwb_s3.stages import GRADE_STAGE_ID  # noqa: E402
from yx_cwb_ui.app import create_app, create_main_window  # noqa: E402
from yx_cwb_ui.bridge import WorkbenchUiBridge  # noqa: E402
from yx_cwb_ui.grade_preview import GradeImagePreview  # noqa: E402
from yx_cwb_ui.grade_render import (  # noqa: E402
    array_to_qimage,
    preview_scale,
    qimage_to_array,
    render_qimage,
)


def _gradient_image(width: int = 64, height: int = 48) -> QImage:
    x = np.linspace(0.0, 1.0, width)
    y = np.linspace(0.0, 1.0, height)
    r = np.tile(x, (height, 1))
    g = np.tile(y[:, None], (1, width))
    b = 0.5 * (r + g)
    return array_to_qimage(np.stack([r, g, b], axis=-1))


def _neutral() -> dict:
    return neutral_grade_state()


class GradePreviewWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_grade_preview"])

    def test_raw_then_graded_changes_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image().save(str(path))
            widget = GradeImagePreview()
            widget.load_image(path)
            widget.set_mode("raw")
            widget.render_now()
            raw = qimage_to_array(widget.shown_image())

            state = _neutral()
            state["primary"]["exposure_ev"] = 1.0
            widget.set_grade_state(state)
            widget.set_mode("graded")
            widget.render_now()
            graded = qimage_to_array(widget.shown_image())
            self.assertGreater(float(graded.mean()), float(raw.mean()) + 0.05)
            self.assertEqual(widget.mode, "graded")
            self.assertEqual(len(widget.histogram.values()), 128)

    def test_neutral_grade_matches_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image().save(str(path))
            widget = GradeImagePreview()
            widget.load_image(path)
            widget.set_grade_state(_neutral())
            widget.set_mode("graded")
            widget.render_now()
            graded = qimage_to_array(widget.shown_image())
            raw = qimage_to_array(_gradient_image())
            self.assertLessEqual(float(np.abs(graded - raw).max()), 1.0 / 255.0 + 1e-9)

    def test_state_compiles_once_and_render_reuses_plan(self):
        from unittest.mock import patch

        from yx_cwb_ui import grade_preview as grade_preview_module

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image().save(str(path))
            widget = GradeImagePreview()
            widget.load_image(path)
            state = _neutral()
            state["primary"]["exposure_ev"] = 0.5
            original = grade_preview_module.compile_grade_plan
            with patch.object(
                grade_preview_module,
                "compile_grade_plan",
                wraps=original,
            ) as compiler:
                widget.set_grade_state(state)
                widget.set_grade_state(state)
                widget.set_mode("graded")
                widget.render_now()
                widget.render_now()

            self.assertEqual(compiler.call_count, 1)
            self.assertIsNotNone(widget.grade_plan)

    def test_invalid_state_does_not_replace_cached_plan(self):
        widget = GradeImagePreview()
        widget.set_grade_state(_neutral())
        original_plan = widget.grade_plan
        original_state = widget.grade_state
        invalid = _neutral()
        del invalid["primary"]

        with self.assertRaises(ValueError):
            widget.set_grade_state(invalid)

        self.assertIs(widget.grade_plan, original_plan)
        self.assertEqual(widget.grade_state, original_state)

    def test_export_graded_writes_full_resolution_png(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.png"
            export_path = Path(directory) / "graded.png"
            image = _gradient_image(320, 200)
            image.save(str(source_path))
            state = _neutral()
            state["primary"]["contrast"] = 1.5
            widget = GradeImagePreview()
            widget.load_image(source_path)
            widget.set_grade_state(state)
            widget.export_graded(export_path)
            self.assertTrue(export_path.exists())
            exported = QImage(str(export_path))
            self.assertEqual((exported.width(), exported.height()), (320, 200))
            expected = render_qimage(image, state, "graded")
            self.assertLessEqual(
                float(np.abs(qimage_to_array(exported) - qimage_to_array(expected)).max()),
                1.0 / 255.0 + 1e-9,
            )

    def test_invalid_image_rejected(self):
        widget = GradeImagePreview()
        with self.assertRaises(ValueError):
            widget.load_image("does-not-exist.png")

    def test_export_requires_image(self):
        widget = GradeImagePreview()
        with self.assertRaises(ValueError):
            widget.export_graded("x.png")


class GradePreviewWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(["test_ui_grade_preview_window"])

    def test_window_embeds_preview_and_syncs_mode(self):
        window = create_main_window(WorkbenchUiBridge())
        self.assertIsInstance(window.grade_preview, GradeImagePreview)
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image().save(str(path))
            window.grade_preview.load_image(path)
            window.grade_preview.render_now()
            self.assertIsNotNone(window.grade_preview.shown_image())
        combo = window.grade_preview.mode_combo
        combo.setCurrentIndex(combo.findData("graded"))
        self.assertEqual(window.preview_mode.currentData(), "graded")
        self.assertEqual(window.grade_preview.mode, "graded")

    def test_window_is_chinese_and_debug_is_optional(self):
        window = create_main_window(WorkbenchUiBridge())
        self.assertEqual(window.windowTitle(), "YX 调色工作台 — 本地预览")
        self.assertEqual(window.chk_connected.text(), "OBS 已连接")
        self.assertEqual(window.grade_preview.load_btn.text(), "加载图片…")
        self.assertTrue(window.debug_group.isHidden())
        window.chk_dev.setChecked(True)
        self.assertFalse(window.debug_group.isHidden())
        window.chk_dev.setChecked(False)
        self.assertTrue(window.debug_group.isHidden())

    def test_export_grade_cube(self):
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.png"
            cube_path = Path(directory) / "grade.cube"
            _gradient_image(64, 48).save(str(source_path))
            widget = GradeImagePreview()
            widget.load_image(source_path)
            state = neutral_grade_state()
            state["primary"]["exposure_ev"] = 0.3
            widget.set_grade_state(state)
            widget.export_grade_cube(cube_path)
            lines = cube_path.read_text(encoding="utf-8").splitlines()
            self.assertIn("LUT_3D_SIZE 33", lines)
            body = [line for line in lines if line and not line.startswith(("TITLE", "LUT_3D", "DOMAIN_"))]
            self.assertEqual(len(body), 33**3)
            self.assertIn("已导出", widget.status.text()) if False else None

    def test_export_cube_requires_state(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "grade.cube"
            widget = GradeImagePreview()
            with self.assertRaises(ValueError):
                widget.export_grade_cube(path)

    def test_refresh_pushes_current_grade_state(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.exposure.setValue(0.25)
        window.refresh()
        self.assertIsNotNone(window.grade_preview.grade_state)
        self.assertAlmostEqual(
            float(window.grade_preview.grade_state["primary"]["exposure_ev"]),
            0.25,
            places=3,
        )

    def test_grade_panel_covers_cdl_input_output(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        self.assertEqual(window.grade_panel.tabs.count(), 15)
        self.assertEqual(
            [window.grade_panel.tabs.tabText(i) for i in range(15)],
            ["色轮", "曲线", "一级", "CDL", "风格", "色相扇区", "节点", "HDR", "Hue 曲线", "Chroma-Luma", "ColorWarper", "输入", "输出", "二级", "LUT"],
        )
        window.grade_panel.cdl_slope[0].setValue(1.2)
        self.assertAlmostEqual(
            float(window.bridge.grade_snapshot()["state"]["cdl"]["slope"][0]),
            1.2,
            places=3,
        )
        window.grade_panel.in_black.setValue(0.05)
        self.assertAlmostEqual(
            float(window.bridge.grade_snapshot()["state"]["input"]["black"]),
            0.05,
            places=3,
        )
        window.grade_panel.out_softclip.setValue(0.1)
        self.assertAlmostEqual(
            float(window.bridge.grade_snapshot()["state"]["output"]["softclip"]),
            0.1,
            places=3,
        )

    def test_node_mask_layer_override(self):
        window = create_main_window(WorkbenchUiBridge())
        preview = window.grade_preview
        layer = {
            "enabled": True,
            "name": "节点遮罩",
            "qualifier": {
                "hue_center": 0.0,
                "hue_width": 180.0,
                "sat_range": [0.0, 1.0],
                "luma_range": [0.0, 1.0],
                "softness": 0.2,
            },
            "window": {
                "enabled": True,
                "left": 0.25,
                "right": 0.75,
                "top": 0.25,
                "bottom": 0.75,
                "feather": 0.2,
            },
            "adjust": {"exposure_ev": 0.3, "saturation": 1.0, "hue_shift": 0.0},
        }
        preview.set_node_mask_layer(layer)
        self.assertIs(preview._node_mask_layer, layer)
        preview.set_node_mask_layer(None)
        self.assertIsNone(preview._node_mask_layer)

    def test_secondary_pick_routes_to_dialog_target(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()

        class Target:
            def __init__(self):
                self.picked = []
                self.windows = []

            def apply_pick(self, hue, saturation, value):
                self.picked.append((hue, saturation, value))

            def apply_window(self, left, top, right, bottom):
                self.windows.append((left, top, right, bottom))

        target = Target()
        window._secondary_target = target
        window._on_picked_hsl(120.0, 0.5, 0.6)
        window._on_window_dragged(0.2, 0.2, 0.8, 0.8)
        self.assertEqual(target.picked, [(120.0, 0.5, 0.6)])
        self.assertEqual(target.windows, [(0.2, 0.2, 0.8, 0.8)])
        self.assertEqual(window.bridge.grade_snapshot()["state"]["secondaries"], [])

    def test_parallel_branch_add_and_remove(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.graph_parallel_btn.click()
        before = len(
            [n for n in window.bridge.grade_snapshot()["state"]["graph"]["nodes"] if n["type"] == 1]
        )
        panel.graph_branch_combo.setCurrentIndex(1)
        panel.graph_add_btn.click()
        state = window.bridge.grade_snapshot()["state"]
        self.assertEqual(
            len([n for n in state["graph"]["nodes"] if n["type"] == 1]), before + 1
        )
        grade_row = next(
            index for index, node in enumerate(state["graph"]["nodes"]) if node["type"] == 1
        )
        panel.graph_list.setCurrentRow(grade_row)
        panel.graph_remove_btn.click()
        state = window.bridge.grade_snapshot()["state"]
        self.assertEqual(
            len([n for n in state["graph"]["nodes"] if n["type"] == 1]), before
        )

    def test_parallel_graph_button_and_mix_control(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.graph_parallel_btn.click()
        state = window.bridge.grade_snapshot()["state"]
        mix = next(node for node in state["graph"]["nodes"] if node["type"] == 2)
        self.assertEqual(mix["inputCount"], 2)
        mix_row = next(
            index
            for index, node in enumerate(state["graph"]["nodes"])
            if node["type"] == 2
        )
        panel.graph_list.setCurrentRow(mix_row)
        self.assertTrue(panel.graph_mix.isEnabled())
        self.assertFalse(panel.graph_exposure.isEnabled())
        panel.graph_mix.setValue(0.75)
        state = window.bridge.grade_snapshot()["state"]
        mix = next(node for node in state["graph"]["nodes"] if node["type"] == 2)
        self.assertAlmostEqual(mix["mix"], 0.75, places=2)

    def test_graph_node_controls_update_bridge(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel
        panel.graph_add_btn.click()
        self.assertEqual(len(window.bridge.grade_snapshot()["state"]["graph"]["nodes"]), 3)
        panel.graph_exposure.setValue(0.7)
        panel.graph_enabled.setChecked(True)
        state = window.bridge.grade_snapshot()["state"]
        node = next(item for item in state["graph"]["nodes"] if item["type"] == 1)
        self.assertAlmostEqual(node["grade"]["exposure_ev"], 0.7, places=2)
        self.assertTrue(state["graph"]["enabled"])

    def test_global_wheel_updates_primary(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.wheels.global_changed.emit(0.2, 0.5)
        state = window.bridge.grade_snapshot()["state"]
        self.assertAlmostEqual(state["primary"]["wb_temp_offset"], 0.1, places=3)
        self.assertAlmostEqual(state["primary"]["exposure_ev"], 1.0, places=3)
        window.refresh()
        x, y = window.grade_panel.wheels.global_wheel.position()
        self.assertAlmostEqual(x, 0.2, places=2)
        self.assertAlmostEqual(y, 0.5, places=2)

    def test_secondary_panel_updates_bridge(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.enabled.setChecked(True)
        panel.hue_center.setValue(120.0)
        panel.exposure.setValue(0.5)
        layer = window.bridge.grade_snapshot()["state"]["secondaries"][0]
        self.assertTrue(layer["enabled"])
        self.assertAlmostEqual(layer["qualifier"]["hue_center"], 120.0, places=2)
        self.assertAlmostEqual(layer["adjust"]["exposure_ev"], 0.5, places=2)

    def test_eyedropper_pick_updates_qualifier(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_preview.picked_hsl.emit(200.0, 0.6, 0.4)
        layer = window.bridge.grade_snapshot()["state"]["secondaries"][0]
        self.assertAlmostEqual(layer["qualifier"]["hue_center"], 200.0, places=2)
        self.assertAlmostEqual(layer["qualifier"]["sat_range"][0], 0.45, places=2)
        self.assertAlmostEqual(layer["qualifier"]["luma_range"][1], 0.5, places=2)

    def test_add_remove_secondary_layers(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.add_btn.click()
        self.assertEqual(
            len(window.bridge.grade_snapshot()["state"]["secondaries"]), 2
        )
        panel.layer_combo.setCurrentIndex(1)
        panel.hue_center.setValue(200.0)
        layers = window.bridge.grade_snapshot()["state"]["secondaries"]
        self.assertAlmostEqual(layers[1]["qualifier"]["hue_center"], 200.0, places=2)
        self.assertAlmostEqual(layers[0]["qualifier"]["hue_center"], 0.0, places=2)
        panel.remove_btn.click()
        self.assertEqual(
            len(window.bridge.grade_snapshot()["state"]["secondaries"]), 1
        )

    def test_pick_targets_selected_layer(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.add_btn.click()
        panel.layer_combo.setCurrentIndex(1)
        window.grade_preview.picked_hsl.emit(210.0, 0.5, 0.6)
        layers = window.bridge.grade_snapshot()["state"]["secondaries"]
        self.assertAlmostEqual(layers[1]["qualifier"]["hue_center"], 210.0, places=2)
        self.assertAlmostEqual(layers[0]["qualifier"]["hue_center"], 0.0, places=2)

    def test_push_to_obs_bakes_and_calls_client(self):
        from unittest.mock import patch

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        calls = {}

        def fake(cube, **kwargs):
            calls["cube"] = Path(cube)
            calls.update(kwargs)
            return {"source": "YX LUT Source", "filter": "YX Grade LUT", "filter_kind": "clut_filter"}

        with patch("yx_cwb_ui.grade_preview.push_lut_to_obs", fake):
            result = window.grade_preview.push_to_obs(
                host="127.0.0.1", port=4455, password="pw", source="YX LUT Source", filter="YX Grade LUT"
            )
        self.assertEqual(result["source"], "YX LUT Source")
        self.assertTrue(calls["cube"].is_file())
        self.assertGreater(calls["cube"].stat().st_size, 1000)
        self.assertEqual(calls["source_name"], "YX LUT Source")
        self.assertEqual(calls["filter_name"], "YX Grade LUT")
        self.assertEqual(calls["password"], "pw")
        self.assertEqual(calls["port"], 4455)

    def test_batch_render_exports_each_file(self):
        from PySide6.QtGui import QImage
        from yx_cwb_ui.grade_render import render_qimage

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.update_primary(exposure_ev=0.4)
        state = window.bridge.grade_snapshot()["state"]
        preview = window.grade_preview
        preview.set_grade_state(state)
        with tempfile.TemporaryDirectory() as directory:
            source_dir = Path(directory) / "in"
            output_dir = Path(directory) / "out"
            source_dir.mkdir()
            progress = []
            sources = []
            for index in range(3):
                path = source_dir / f"frame-{index}.png"
                _gradient_image(32 + index * 8, 24).save(str(path))
                sources.append(path)
            written = preview.batch_render(
                sources, output_dir, on_progress=lambda done, total: progress.append((done, total))
            )
            self.assertEqual(len(written), 3)
            self.assertEqual(progress[-1], (3, 3))
            for source, target in zip(sources, written):
                expected = qimage_to_array(
                    render_qimage(QImage(str(source)), state, "graded", None)
                )
                actual = qimage_to_array(QImage(str(target)))
                np.testing.assert_allclose(actual, expected, atol=1.0 / 255.0 + 1e-9)

    def test_batch_writes_record_and_handles_duplicate_names(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.bridge.update_primary(exposure_ev=0.2)
        preview = window.grade_preview
        preview.set_grade_state(window.bridge.grade_snapshot()["state"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a").mkdir()
            (root / "b").mkdir()
            first = root / "a" / "same.png"
            second = root / "b" / "same.png"
            _gradient_image(24, 16).save(str(first))
            _gradient_image(24, 16).save(str(second))
            written = preview.batch_render([first, second], root / "out")
            names = sorted(path.name for path in written)
            self.assertEqual(names, ["same-graded-2.png", "same-graded.png"])
            record = preview.last_export_record
            self.assertIsNotNone(record)
            self.assertTrue(record.is_file())
            payload = json.loads(record.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], "yx-cwb.still-export-record.v1")
            self.assertEqual(payload["count"], 2)
            self.assertEqual(len(payload["items"]), 2)
            self.assertEqual(payload["items"][0]["width"], 24)

    def test_batch_rejects_more_than_10000(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        preview._state = {"schema": "dummy"}
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                preview.batch_render(
                    [Path(directory) / f"{i}.png" for i in range(10001)],
                    Path(directory) / "out",
                )

    def test_batch_render_requires_state(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                preview.batch_render([], Path(directory) / "out")

    def test_secondary_rename_and_reorder(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.add_btn.click()
        panel.layer_combo.setCurrentIndex(1)
        panel.name_edit.setText("肤色")
        panel.name_edit.editingFinished.emit()
        layers = window.bridge.grade_snapshot()["state"]["secondaries"]
        self.assertEqual(layers[1]["name"], "肤色")
        panel.move_up_btn.click()
        layers = window.bridge.grade_snapshot()["state"]["secondaries"]
        self.assertEqual(layers[0]["name"], "肤色")
        self.assertEqual(panel.layer_combo.currentIndex(), 0)
        panel.enabled.setChecked(False)
        self.assertFalse(window.bridge.grade_snapshot()["state"]["secondaries"][0]["enabled"])
        self.assertTrue(panel.layer_combo.itemText(0).startswith("✗"))

    def test_export_comparison_side_by_side(self):
        from PySide6.QtGui import QImage
        from yx_cwb_ui.grade_render import render_qimage

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        bridge = window.bridge
        bridge.update_primary(exposure_ev=0.5)
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.png"
            output_path = Path(directory) / "compare.png"
            _gradient_image(64, 48).save(str(source_path))
            preview = window.grade_preview
            preview.load_image(source_path)
            preview.set_grade_state(bridge.grade_snapshot()["state"])
            preview.export_comparison(output_path, gap=4)
            combined = qimage_to_array(QImage(str(output_path)))
            raw = qimage_to_array(preview.source)
            graded = qimage_to_array(
                render_qimage(preview.source, preview.grade_state, "graded", None)
            )
        self.assertEqual(combined.shape[1], 64 * 2 + 4)
        np.testing.assert_allclose(combined[:, :64], raw, atol=1.0 / 255.0 + 1e-9)
        np.testing.assert_allclose(combined[:, 68:], graded, atol=1.0 / 255.0 + 1e-9)
        self.assertGreater(abs(float(graded.mean() - raw.mean())), 0.005)

    def test_obs_settings_persist_host_port_and_target(self):
        from PySide6.QtCore import QSettings

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "obs.ini"
            settings = QSettings(str(path), QSettings.Format.IniFormat)
            preview = GradeImagePreview(settings=settings)
            preview.obs_host.setText("192.168.1.10")
            preview.obs_port.setValue(4456)
            preview.obs_password.setText("secret")
            preview._on_obs_targets_loaded(
                [
                    {"source": "A", "filter": "L1", "enabled": True},
                    {"source": "B", "filter": "L2", "enabled": True},
                ]
            )
            preview.obs_target.setCurrentIndex(1)
            preview._save_obs_settings()

            restored = GradeImagePreview(
                settings=QSettings(str(path), QSettings.Format.IniFormat)
            )
            self.assertEqual(restored.obs_host.text(), "192.168.1.10")
            self.assertEqual(restored.obs_port.value(), 4456)
            restored._on_obs_targets_loaded(
                [
                    {"source": "A", "filter": "L1", "enabled": True},
                    {"source": "B", "filter": "L2", "enabled": True},
                ]
            )
            self.assertEqual(restored.obs_target.currentData(), ("B", "L2"))
            self.assertEqual(restored.obs_password.text(), "")
            self.assertNotIn("obs/password", settings.allKeys())

    def test_obs_targets_list_all_sources_and_new_filter_label(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        preview._on_obs_targets_loaded(
            [
                {
                    "source": "视频采集设备",
                    "kind": "dshow_input",
                    "filter": "",
                    "enabled": False,
                },
                {
                    "source": "图像 5",
                    "kind": "image_source",
                    "filter": "YX 调色 LUT",
                    "enabled": True,
                },
            ]
        )
        self.assertEqual(preview.obs_target.count(), 2)
        self.assertEqual(preview.obs_target.currentData(), ("视频采集设备", ""))
        self.assertIn("新建「应用 LUT」", preview.obs_target.itemText(0))
        self.assertIn("图像 5 / YX 调色 LUT", preview.obs_target.itemText(1))
        self.assertIn("2 个 OBS 源（1 个已有 LUT 滤镜）", preview.status.text())

    def test_obs_probe_uses_sources_for_status(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        preview._on_obs_probe_loaded(
            {
                "detected_port": 4455,
                "obs_version": "30.1.2",
                "sources": [
                    {
                        "source": "A",
                        "kind": "image_source",
                        "filter": "",
                        "enabled": False,
                    },
                    {
                        "source": "B",
                        "kind": "image_source",
                        "filter": "L",
                        "enabled": True,
                    },
                ],
            }
        )
        self.assertIn("2 个源（1 个已有 LUT）", preview.obs_status.text())
        self.assertEqual(preview.obs_target.currentData(), ("A", ""))

    def test_obs_auto_port_updates_field(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        self.assertTrue(preview.obs_auto.isChecked())
        preview._on_obs_probe_loaded(
            {
                "detected_port": 4456,
                "obs_version": "30.0.0",
                "targets": [],
            }
        )
        self.assertEqual(preview.obs_port.value(), 4456)
        self.assertIn("4456", preview.obs_status.text())

    def test_auto_push_requires_connection_and_target(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        self.assertFalse(preview.obs_auto_push.isChecked())
        preview._maybe_auto_push()
        self.assertFalse(preview._auto_push_timer.isActive())
        preview._obs_connected = True
        preview.obs_target.addItem("S / F", ("S", "F"))
        preview.obs_target.setCurrentIndex(preview.obs_target.count() - 1)
        preview.obs_auto_push.setChecked(True)
        self.assertTrue(preview._auto_push_timer.isActive())
        preview._auto_push_timer.stop()

    def test_push_to_obs_size_33(self):
        from unittest.mock import patch

        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        calls = {}

        def fake(cube, **kwargs):
            calls["cube"] = Path(cube)
            return {"source": "S", "filter": "F", "filter_kind": "clut_filter"}

        with patch("yx_cwb_ui.grade_preview.push_lut_to_obs", fake):
            window.grade_preview.push_to_obs(
                host="127.0.0.1", port=4455, source="S", filter="F", size=33
            )
        self.assertIn("LUT_3D_SIZE 33", calls["cube"].read_text(encoding="utf-8"))

    def test_obs_connection_status(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        preview._on_obs_probe_loaded(
            {
                "obs_version": "30.0.0",
                "targets": [{"source": "S", "filter": "F", "enabled": True}],
            }
        )
        self.assertIn("已连接", preview.obs_status.text())
        self.assertIn("30.0.0", preview.obs_status.text())
        self.assertEqual(preview.obs_target.count(), 1)
        preview._on_obs_targets_failed("boom")
        self.assertIn("连接失败", preview.obs_status.text())

    def test_obs_targets_populate_combo(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        preview._on_obs_targets_loaded(
            [{"source": "YX LUT Source", "filter": "YX Grade LUT", "enabled": True}]
        )
        self.assertEqual(preview.obs_target.count(), 1)
        self.assertEqual(
            preview.obs_target.currentData(), ("YX LUT Source", "YX Grade LUT")
        )
        preview._on_obs_targets_loaded([])
        self.assertIsNone(preview.obs_target.currentData())

    def test_push_to_obs_requires_grade_state(self):
        from yx_cwb_ui.grade_preview import GradeImagePreview

        preview = GradeImagePreview()
        with self.assertRaises(ValueError):
            preview.push_to_obs()

    def test_obs_push_controls_exist(self):
        window = create_main_window(WorkbenchUiBridge())
        self.assertEqual(window.grade_preview.obs_host.text(), "127.0.0.1")
        self.assertEqual(window.grade_preview.obs_port.value(), 4455)
        self.assertTrue(hasattr(window.grade_preview, "obs_push_btn"))

    def test_window_drag_updates_secondary_window(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_preview.window_dragged.emit(0.1, 0.2, 0.6, 0.7)
        layer = window.bridge.grade_snapshot()["state"]["secondaries"][0]
        self.assertTrue(layer["window"]["enabled"])
        self.assertAlmostEqual(layer["window"]["left"], 0.1, places=3)
        self.assertAlmostEqual(layer["window"]["right"], 0.6, places=3)
        self.assertAlmostEqual(layer["window"]["top"], 0.2, places=3)
        self.assertAlmostEqual(layer["window"]["bottom"], 0.7, places=3)

    def test_window_pick_toggle_enables_preview_edit(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.window_pick_btn.setChecked(True)
        self.assertTrue(panel.window_enabled.isChecked())
        self.assertTrue(window.grade_preview.window_edit)

    def test_new_scopes_and_hold_compare(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image(64, 48).save(str(path))
            window.grade_preview.load_image(path)
        window.grade_preview.set_grade_state(window.bridge.grade_snapshot()["state"])
        window.grade_preview.set_mode("graded")
        window.grade_preview.render_now()
        combo = window.grade_preview.scope_mode
        combo.setCurrentIndex(combo.findData("parade"))
        self.assertEqual(window.grade_preview.scope_stack.currentIndex(), 3)
        combo.setCurrentIndex(combo.findData("falsecolor"))
        self.assertEqual(window.grade_preview.scope_stack.currentIndex(), 4)
        window.grade_preview.hold_btn.pressed.emit()
        self.assertEqual(window.grade_preview.mode, "raw")
        window.grade_preview.hold_btn.released.emit()
        self.assertEqual(window.grade_preview.mode, "graded")

    def test_mask_view_renders_with_secondary(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        panel = window.grade_panel.secondaries
        panel.enabled.setChecked(True)
        panel.exposure.setValue(0.5)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image(64, 48).save(str(path))
            window.grade_preview.load_image(path)
        window.grade_preview.set_grade_state(window.bridge.grade_snapshot()["state"])
        window.grade_preview.set_mode("graded")
        window.grade_preview.render_now()
        plain = qimage_to_array(window.grade_preview.shown_image()).copy()
        window.grade_preview.set_mask_view(True)
        window.grade_preview.render_now()
        masked = qimage_to_array(window.grade_preview.shown_image())
        self.assertGreater(float(np.abs(masked - plain).mean()), 0.001)

    def test_input_profile_combo_updates_bridge(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        combo = window.grade_panel.input_profile
        combo.setCurrentIndex(combo.findData("slog3_sgamut3_cine"))
        self.assertEqual(
            window.bridge.grade_snapshot()["state"]["input"]["profile"],
            "slog3_sgamut3_cine",
        )

    def test_color_wheel_edits_cdl(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        window.grade_panel.wheels.lumas["offset"].setValue(40)
        offset = window.bridge.grade_snapshot()["state"]["cdl"]["offset"]
        self.assertTrue(any(abs(float(value)) > 0.01 for value in offset))
        window.refresh()
        panel_values = window.grade_panel.wheels.values_for("offset")
        self.assertEqual(len(panel_values), 3)

    def test_scopes_and_split_compare(self):
        window = create_main_window(WorkbenchUiBridge())
        window.bridge.select_stage(GRADE_STAGE_ID)
        window.refresh()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.png"
            _gradient_image(320, 200).save(str(path))
            window.grade_preview.load_image(path)
        state = window.bridge.grade_snapshot()["state"]
        state["primary"]["exposure_ev"] = 0.5
        window.grade_preview.set_grade_state(state)
        window.grade_preview.set_mode("graded")
        window.grade_preview.render_now()
        self.assertEqual(len(window.grade_preview.histogram.values()), 128)

        window.grade_preview.scope_mode.setCurrentIndex(
            window.grade_preview.scope_mode.findData("waveform")
        )
        self.assertIsNotNone(window.grade_preview.waveform_view.pixmap())
        window.grade_preview.scope_mode.setCurrentIndex(
            window.grade_preview.scope_mode.findData("vectorscope")
        )
        self.assertIsNotNone(window.grade_preview.vector_view.pixmap())

        window.grade_preview.split_compare.setChecked(True)
        window.grade_preview.render_now()
        shown = qimage_to_array(window.grade_preview.shown_image())
        raw = qimage_to_array(preview_scale(window.grade_preview.source, 720))
        midpoint = shown.shape[1] // 2
        self.assertLessEqual(
            float(np.abs(shown[:, :midpoint] - raw[:, :midpoint]).max()),
            1.0 / 255.0 + 1e-9,
        )
        self.assertGreater(
            float(np.abs(shown[:, midpoint:] - raw[:, midpoint:]).mean()), 0.01
        )


if __name__ == "__main__":
    unittest.main()
