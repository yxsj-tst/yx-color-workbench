"""P7 S6: install/upgrade/rollback planning and OBS support matrix."""

from .artifacts import ROLES, Artifact, validate_release_set
from .matrix import SUPPORTED_OBS_MAJORS, classify_obs_support, obs_major, parse_obs_version
from .planner import DeviceInstallState, plan_install, plan_rollback, plan_upgrade
from .protocol import ProtocolError

__all__ = [
    "ROLES",
    "Artifact",
    "validate_release_set",
    "SUPPORTED_OBS_MAJORS",
    "classify_obs_support",
    "obs_major",
    "parse_obs_version",
    "DeviceInstallState",
    "plan_install",
    "plan_upgrade",
    "plan_rollback",
    "ProtocolError",
]
