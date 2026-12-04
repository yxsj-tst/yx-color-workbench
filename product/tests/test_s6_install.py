"""S6 install planner tests. Never installs or kills OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s6.artifacts import Artifact, validate_release_set  # noqa: E402
from yx_cwb_s6.matrix import SUPPORTED_OBS_MAJORS, classify_obs_support  # noqa: E402
from yx_cwb_s6.planner import DeviceInstallState, plan_install, plan_rollback, plan_upgrade  # noqa: E402
from yx_cwb_s6.protocol import ProtocolError  # noqa: E402


def _release(major: int = 30) -> list[Artifact]:
    return [
        Artifact(role="workbench", filename="workbench.zip", sha256="a" * 64),
        Artifact(role="backup_entry", filename="backup-entry.zip", sha256="b" * 64),
        Artifact(role="obs_plugin", filename=f"plugin-obs{major}.zip", sha256="c" * 64, obs_major=major),
    ]


class MatrixTests(unittest.TestCase):
    def test_supported_majors_by_major_not_patch(self):
        self.assertEqual(SUPPORTED_OBS_MAJORS, frozenset({30, 33}))
        for version in ("30.0.0", "30.2.1", "33.0.3", "33.1.0"):
            hit = classify_obs_support(version)
            self.assertEqual(hit["status"], "supported", version)
            self.assertEqual(hit["reason"], "ok", version)
        for version in ("29.0.0", "31.0.0", "32.0.0"):
            bad = classify_obs_support(version)
            self.assertEqual(bad["status"], "unsupported", version)
            self.assertEqual(bad["reason"], "obs_major_unsupported", version)
        with self.assertRaises(ProtocolError):
            classify_obs_support("30")


class InstallPlanTests(unittest.TestCase):
    def test_install_plan_when_idle(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        plan = plan_install(state, _release(30))
        self.assertTrue(plan["allowed"])
        self.assertFalse(plan["force_kill_obs"])
        self.assertEqual(plan["obs_major"], 30)
        self.assertEqual(
            [step["action"] for step in plan["steps"]],
            [
                "stage_artifact",
                "stage_artifact",
                "stage_artifact",
                "verify_hashes",
                "register_entries",
            ],
        )
        roles = [step["role"] for step in plan["steps"] if step["action"] == "stage_artifact"]
        self.assertEqual(roles, ["backup_entry", "obs_plugin", "workbench"])

    def test_install_refuses_when_obs_running(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=True)
        plan = plan_install(state, _release(30))
        self.assertFalse(plan["allowed"])
        self.assertEqual(plan["reason"], "obs_running")
        self.assertEqual(plan["guidance"], "exit_obs_and_retry")
        self.assertFalse(plan["force_kill_obs"])

    def test_install_refuses_unsupported_obs(self):
        state = DeviceInstallState(obs_version="31.1.0", obs_running=False)
        plan = plan_install(state, _release(31))
        self.assertFalse(plan["allowed"])
        self.assertEqual(plan["reason"], "obs_major_unsupported")

    def test_install_rejects_plugin_major_mismatch(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        with self.assertRaises(ProtocolError):
            plan_install(state, _release(33))

    def test_install_rejects_incomplete_release_set(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        incomplete = [
            Artifact(role="workbench", filename="workbench.zip", sha256="a" * 64),
            Artifact(role="obs_plugin", filename="plugin-obs30.zip", sha256="c" * 64, obs_major=30),
        ]
        with self.assertRaises(ProtocolError):
            plan_install(state, incomplete)
        with self.assertRaises(ProtocolError):
            validate_release_set(incomplete, obs_major=30)

    def test_install_rejects_duplicate_role(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        dup = _release(30) + [
            Artifact(role="workbench", filename="workbench-b.zip", sha256="d" * 64),
        ]
        with self.assertRaises(ProtocolError):
            plan_install(state, dup)
        with self.assertRaises(ProtocolError):
            validate_release_set(dup, obs_major=30)


class UpgradeRollbackTests(unittest.TestCase):
    def test_upgrade_records_restore_point(self):
        state = DeviceInstallState(
            obs_version="33.0.3",
            obs_running=False,
            installed={
                "workbench": "1" * 64,
                "obs_plugin": "2" * 64,
                "backup_entry": "3" * 64,
            },
        )
        plan = plan_upgrade(state, _release(33))
        self.assertTrue(plan["allowed"])
        self.assertEqual(plan["restore_point"]["workbench"], "1" * 64)
        self.assertEqual(plan["steps"][0]["action"], "record_restore_point")
        self.assertFalse(plan["force_kill_obs"])

    def test_upgrade_refuses_when_obs_running(self):
        state = DeviceInstallState(
            obs_version="30.0.0",
            obs_running=True,
            installed={"workbench": "1" * 64, "obs_plugin": "2" * 64, "backup_entry": "3" * 64},
        )
        plan = plan_upgrade(state, _release(30))
        self.assertEqual(plan["reason"], "obs_running")
        self.assertFalse(plan["force_kill_obs"])

    def test_rollback_only_verified_hashes(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        state.mark_verified("a" * 64)
        state.mark_verified("b" * 64)
        ok = plan_rollback(
            state,
            target_sha256_by_role={"workbench": "a" * 64, "backup_entry": "b" * 64},
        )
        self.assertTrue(ok["allowed"])
        self.assertFalse(ok["force_kill_obs"])
        self.assertIn("steps", ok)

        unknown_only = plan_rollback(state, target_sha256_by_role={"workbench": "f" * 64})
        self.assertFalse(unknown_only["allowed"])
        self.assertEqual(unknown_only["reason"], "unverified_rollback_target")
        self.assertNotIn("steps", unknown_only)

        # Mixed: one verified + one unknown must still fail closed.
        mixed = plan_rollback(
            state,
            target_sha256_by_role={"workbench": "a" * 64, "backup_entry": "f" * 64},
        )
        self.assertFalse(mixed["allowed"])
        self.assertEqual(mixed["reason"], "unverified_rollback_target")
        self.assertNotIn("steps", mixed)

    def test_rollback_refuses_when_obs_running(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=True)
        state.mark_verified("a" * 64)
        plan = plan_rollback(state, target_sha256_by_role={"workbench": "a" * 64})
        self.assertEqual(plan["reason"], "obs_running")
        self.assertFalse(plan["force_kill_obs"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
