"""S5 delivery backup tests. Never starts OBS or UI."""

from __future__ import annotations

import hashlib
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s2.grade_state import neutral_grade_state  # noqa: E402
from yx_cwb_s5.package import BindingSpec, ResourceBlob, build_delivery_backup, sha256_hex  # noqa: E402
from yx_cwb_s5.protocol import ProtocolError  # noqa: E402
from yx_cwb_s5.restore import DeviceBinding, RestoreSession  # noqa: E402
from yx_cwb_s5.verify import verify_delivery_backup  # noqa: E402


def _lut(payload: bytes = b"lut-bytes-v1") -> ResourceBlob:
    return ResourceBlob(
        sha256=sha256_hex(payload),
        role="lut",
        license="customer-owned",
        required=True,
        payload=payload,
    )


def _binding(fid: str = "filter-1", source: str = "source-1") -> BindingSpec:
    return BindingSpec(
        filter_instance_id=fid,
        source_uuid=source,
        obs_context_id="ctx-1",
        install_id="install-1",
        display_name="主机位",
    )


def _build(**kwargs):
    binding = kwargs.pop("binding", _binding())
    resources = kwargs.pop("resources", [_lut()])
    grades = kwargs.pop("grades", {binding.filter_instance_id: neutral_grade_state(revision=3)})
    return build_delivery_backup(
        product_version="0.1.0-lab.0",
        created_at_utc="2026-12-04T00:00:00Z",
        hostname_hash="abcd",
        os_name="Windows",
        obs_version="30.0.0",
        bindings=[binding],
        grades=grades,
        resources=resources,
        **kwargs,
    )


class BuildTests(unittest.TestCase):
    def test_build_layout_and_sidecar(self):
        built = _build()
        self.assertTrue(built.package_sha256)
        self.assertIn(built.package_sha256, built.sidecar_text)
        with zipfile.ZipFile(io.BytesIO(built.package_bytes)) as zf:
            names = set(zf.namelist())
        self.assertIn("manifest.json", names)
        self.assertIn("integrity/files.sha256", names)
        self.assertIn("resources/index.json", names)
        self.assertIn("grade/filter-1.json", names)
        self.assertTrue(any(n.startswith("resources/") and n != "resources/index.json" for n in names))
        verified = verify_delivery_backup(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        self.assertTrue(verified.ok)
        self.assertEqual(verified.reason, "ok")

    def test_blocks_create_while_streaming(self):
        with self.assertRaises(ProtocolError):
            _build(streaming=True)
        with self.assertRaises(ProtocolError):
            _build(recording=True)


class VerifyNegativeTests(unittest.TestCase):
    def test_b01_missing_required_resource(self):
        built = _build()
        with zipfile.ZipFile(io.BytesIO(built.package_bytes), "r") as src:
            members = {
                name: src.read(name)
                for name in src.namelist()
                if name != "integrity/files.sha256"
                and not (name.startswith("resources/") and name != "resources/index.json")
            }
        lines = [f"{sha256_hex(blob)}  {path}" for path, blob in sorted(members.items())]
        members["integrity/files.sha256"] = ("\n".join(lines) + "\n").encode("utf-8")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as dst:
            for path, blob in sorted(members.items()):
                dst.writestr(path, blob)
        package = buf.getvalue()
        sidecar = f"{sha256_hex(package)}  backup.yxcb\n"
        result = verify_delivery_backup(package_bytes=package, sidecar_text=sidecar)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "missing_required_resource")

    def test_b02_tampered_grade(self):
        built = _build()
        with zipfile.ZipFile(io.BytesIO(built.package_bytes), "r") as src:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as dst:
                for info in src.infolist():
                    data = src.read(info.filename)
                    if info.filename == "grade/filter-1.json":
                        obj = json.loads(data.decode("utf-8"))
                        obj["revision"] = obj["revision"] + 1
                        data = (json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode("utf-8")
                    if info.filename == "integrity/files.sha256":
                        continue
                    dst.writestr(info.filename, data)
                members = {i.filename: dst.read(i.filename) for i in dst.infolist()}
                lines = [f"{sha256_hex(blob)}  {path}" for path, blob in sorted(members.items())]
                # Keep stale integrity so hash check fails (tamper detection).
                dst.writestr("integrity/files.sha256", src.read("integrity/files.sha256"))
            package = buf.getvalue()
        sidecar = f"{sha256_hex(package)}  backup.yxcb\n"
        result = verify_delivery_backup(package_bytes=package, sidecar_text=sidecar)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "integrity_mismatch")

    def test_b05_future_schema_without_migration(self):
        built = _build(schema_versions={"grade_state": 9, "binding": 0})
        # build_delivery_backup validates manifest which allows higher schema ints;
        # verify must reject without migration.
        result = verify_delivery_backup(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.reason, "future_schema")


class RestoreGateTests(unittest.TestCase):
    def test_b03_streaming_blocks_restore(self):
        built = _build()
        session = RestoreSession(
            device_inventory=[
                DeviceBinding("filter-1", "source-1", "ctx-1", "install-1"),
            ],
            current_grades={"filter-1": neutral_grade_state(revision=1)},
            streaming=True,
        )
        result = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        self.assertFalse(result["allowed"])
        self.assertEqual(result["reason"], "streaming_or_recording")
        self.assertIsNone(session.restore_point)

    def test_b04_missing_source_rejected(self):
        built = _build()
        session = RestoreSession(
            device_inventory=[
                DeviceBinding("filter-1", "other-source", "ctx-1", "install-1"),
            ],
            current_grades={"filter-1": neutral_grade_state(revision=1)},
        )
        result = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        self.assertFalse(result["allowed"])
        self.assertEqual(result["reason"], "device_mismatch")

    def test_b06_crash_returns_to_restore_point(self):
        built = _build()
        before = neutral_grade_state(revision=1)
        session = RestoreSession(
            device_inventory=[
                DeviceBinding("filter-1", "source-1", "ctx-1", "install-1"),
            ],
            current_grades={"filter-1": before},
        )
        began = session.begin_restore(
            package_bytes=built.package_bytes,
            sidecar_text=built.sidecar_text,
        )
        self.assertEqual(began["reason"], "restore_point_taken")
        session.simulate_crash_during_apply()
        recovered = session.reopen_after_crash()
        self.assertEqual(recovered["status"], "rolled_back")
        self.assertEqual(recovered["reason"], "restore_point")
        self.assertEqual(recovered["grades"]["filter-1"]["revision"], 1)
        self.assertFalse(session.applying)

        # Happy path commit after a fresh begin.
        session2 = RestoreSession(
            device_inventory=[
                DeviceBinding("filter-1", "source-1", "ctx-1", "install-1"),
            ],
            current_grades={"filter-1": before},
        )
        session2.begin_restore(package_bytes=built.package_bytes, sidecar_text=built.sidecar_text)
        committed = session2.commit_restore()
        self.assertEqual(committed["status"], "committed")
        self.assertEqual(committed["grades"]["filter-1"]["revision"], 3)


class SidecarTests(unittest.TestCase):
    def test_external_hash_mismatch(self):
        built = _build()
        bad = f"{'0' * 64}  backup.yxcb\n"
        result = verify_delivery_backup(package_bytes=built.package_bytes, sidecar_text=bad)
        self.assertEqual(result.reason, "external_hash_mismatch")


if __name__ == "__main__":
    unittest.main(verbosity=2)
