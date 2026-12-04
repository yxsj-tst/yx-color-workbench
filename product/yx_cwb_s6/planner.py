"""Install / upgrade / rollback planners. Never kills OBS."""

from __future__ import annotations

from dataclasses import dataclass, field

from .artifacts import Artifact, validate_release_set
from .matrix import classify_obs_support, obs_major
from .protocol import as_bool, as_str, require


@dataclass
class DeviceInstallState:
    obs_version: str
    obs_running: bool = False
    installed: dict[str, str] = field(default_factory=dict)  # role -> sha256
    verified_artifact_sha256: set[str] = field(default_factory=set)

    def mark_verified(self, sha256: str) -> None:
        self.verified_artifact_sha256.add(as_str(sha256, label="sha256"))


def _refuse_if_obs_running(state: DeviceInstallState) -> dict | None:
    if as_bool(state.obs_running, label="obs_running"):
        return {
            "allowed": False,
            "reason": "obs_running",
            "guidance": "exit_obs_and_retry",
            "force_kill_obs": False,
        }
    return None


def plan_install(state: DeviceInstallState, artifacts: list[Artifact]) -> dict:
    blocked = _refuse_if_obs_running(state)
    if blocked is not None:
        return blocked
    support = classify_obs_support(state.obs_version)
    if support["status"] != "supported":
        return {"allowed": False, "reason": support["reason"], "major": support["major"]}
    major = obs_major(state.obs_version)
    release = validate_release_set(artifacts, obs_major=major)
    steps = [
        {"action": "stage_artifact", "role": item.role, "filename": item.filename, "sha256": item.sha256}
        for item in sorted(release, key=lambda a: a.role)
    ]
    steps.append({"action": "verify_hashes"})
    steps.append({"action": "register_entries"})
    return {
        "allowed": True,
        "reason": "ok",
        "obs_major": major,
        "force_kill_obs": False,
        "steps": steps,
        "artifacts": [{"role": a.role, "sha256": a.sha256, "filename": a.filename} for a in release],
    }


def plan_upgrade(state: DeviceInstallState, artifacts: list[Artifact]) -> dict:
    blocked = _refuse_if_obs_running(state)
    if blocked is not None:
        return blocked
    support = classify_obs_support(state.obs_version)
    if support["status"] != "supported":
        return {"allowed": False, "reason": support["reason"], "major": support["major"]}
    require(len(state.installed) > 0, "nothing installed to upgrade")
    major = obs_major(state.obs_version)
    release = validate_release_set(artifacts, obs_major=major)
    restore_point = dict(state.installed)
    steps = [
        {"action": "record_restore_point", "installed": dict(restore_point)},
        *[
            {"action": "replace_artifact", "role": item.role, "filename": item.filename, "sha256": item.sha256}
            for item in sorted(release, key=lambda a: a.role)
        ],
        {"action": "verify_hashes"},
    ]
    return {
        "allowed": True,
        "reason": "ok",
        "obs_major": major,
        "force_kill_obs": False,
        "restore_point": restore_point,
        "steps": steps,
    }


def plan_rollback(state: DeviceInstallState, *, target_sha256_by_role: dict[str, str]) -> dict:
    blocked = _refuse_if_obs_running(state)
    if blocked is not None:
        return blocked
    require(isinstance(target_sha256_by_role, dict) and target_sha256_by_role, "rollback targets required")
    for role, digest in target_sha256_by_role.items():
        as_str(role, label="role")
        digest = as_str(digest, label="sha256")
        if digest not in state.verified_artifact_sha256:
            return {"allowed": False, "reason": "unverified_rollback_target", "role": role, "sha256": digest}
    steps = [
        {"action": "restore_artifact", "role": role, "sha256": digest}
        for role, digest in sorted(target_sha256_by_role.items())
    ]
    steps.append({"action": "verify_hashes"})
    return {
        "allowed": True,
        "reason": "ok",
        "force_kill_obs": False,
        "steps": steps,
    }
