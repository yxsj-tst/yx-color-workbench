"""S6 install planner tests. Never installs or kills OBS."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_s6.artifacts import Artifact  # noqa: E402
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
    def test_supported_majors(self):
        self.assertEqual(SUPPORTED_OBS_MAJORS, frozenset({30, 33}))
        self.assertEqual(classify_obs_support("30.0.0")["status"], "supported")
        self.assertEqual(classify_obs_support("33.0.3")["status"], "supported")
        bad = classify_obs_support("31.0.0")
        self.assertEqual(bad["status"], "unsupported")
        self.assertEqual(bad["reason"], "obs_major_unsupported")
        with self.assertRaises(ProtocolError):
            classify_obs_support("30")


class InstallPlanTests(unittest.TestCase):
    def test_install_plan_when_idle(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=False)
        plan = plan_install(state, _release(30))
        self.assertTrue(plan["allowed"])
        self.assertFalse(plan["force_kill_obs"])
        self.assertEqual(plan["obs_major"], 30)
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
        bad = plan_rollback(state, target_sha256_by_role={"workbench": "f" * 64})
        self.assertFalse(bad["allowed"])
        self.assertEqual(bad["reason"], "unverified_rollback_target")

    def test_rollback_refuses_when_obs_running(self):
        state = DeviceInstallState(obs_version="30.0.0", obs_running=True)
        state.mark_verified("a" * 64)
        plan = plan_rollback(state, target_sha256_by_role={"workbench": "a" * 64})
        self.assertEqual(plan["reason"], "obs_running")
        self.assertFalse(plan["force_kill_obs"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
