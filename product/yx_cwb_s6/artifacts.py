"""Release artifact inventory for workbench / plugin / backup entry."""

from __future__ import annotations

from dataclasses import dataclass

from .protocol import ProtocolError, as_int, as_str, require

ROLES = frozenset({"workbench", "obs_plugin", "backup_entry"})
_SHA_RE_LEN = 64


@dataclass(frozen=True)
class Artifact:
    role: str
    filename: str
    sha256: str
    obs_major: int | None = None

    def __post_init__(self) -> None:
        require(self.role in ROLES, "unknown artifact role")
        as_str(self.filename, label="filename")
        digest = as_str(self.sha256, label="sha256")
        require(len(digest) == _SHA_RE_LEN and all(c in "0123456789abcdef" for c in digest), "sha256 must be lowercase hex")
        if self.role == "obs_plugin":
            as_int(self.obs_major, label="obs_major", minimum=1)
        elif self.obs_major is not None:
            raise ProtocolError("obs_major only allowed on obs_plugin")


def validate_release_set(artifacts: list[Artifact], *, obs_major: int) -> list[Artifact]:
    require(isinstance(artifacts, list) and len(artifacts) >= 1, "artifacts required")
    roles = [item.role for item in artifacts]
    require(set(roles) == ROLES, "release must include workbench, obs_plugin, backup_entry")
    for role in ROLES:
        require(roles.count(role) == 1, f"exactly one {role} per plan")
    plugins = [item for item in artifacts if item.role == "obs_plugin"]
    require(plugins[0].obs_major == obs_major, "plugin obs_major mismatch")
    digests = [item.sha256 for item in artifacts]
    require(len(set(digests)) == len(digests), "duplicate artifact sha256")
    return list(artifacts)
