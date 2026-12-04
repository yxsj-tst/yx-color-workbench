"""Isolation run book. Records §2.1 results; never starts OBS."""

from __future__ import annotations

from dataclasses import dataclass, field

from yx_cwb_a1.catalog import ALLOWED_RESULT, FUNCTIONAL_IDS
from yx_cwb_a1.session import AcceptanceSession

from .procedures import PROCEDURES, PROCEDURE_IDS, require_catalog_alignment
from .protocol import ProtocolError, as_bool, as_str, require


@dataclass
class IsolationRunBook:
    isolation_authorized: bool = False
    release_sha: str = ""
    obs_version: str = ""
    results: dict[str, dict] = field(default_factory=dict)

    def __post_init__(self) -> None:
        require_catalog_alignment()
        self.isolation_authorized = as_bool(
            self.isolation_authorized, label="isolation_authorized"
        )

    def procedures(self) -> list[dict]:
        return [dict(item) for item in PROCEDURES]

    def begin(self, *, release_sha: str, obs_version: str) -> None:
        self.release_sha = as_str(release_sha, label="release_sha")
        require(len(self.release_sha) >= 7, "release_sha too short")
        self.obs_version = as_str(obs_version, label="obs_version")
        self.results = {}

    def record(
        self,
        item_id: str,
        *,
        result: str,
        evidence: dict[str, object],
    ) -> None:
        item_id = as_str(item_id, label="item_id")
        require(item_id in PROCEDURE_IDS, "unknown procedure")
        result = as_str(result, label="result")
        require(result in ALLOWED_RESULT, "invalid result")
        require(isinstance(evidence, dict) and evidence, "evidence required")
        notes = as_str(evidence.get("notes"), label="notes")
        if result == "pass" and not self.isolation_authorized:
            raise ProtocolError("procedure pass requires isolation_authorized")
        if result == "pass":
            proc = next(item for item in PROCEDURES if item["id"] == item_id)
            for key in proc["required_evidence"]:
                require(key in evidence, f"missing evidence field {key}")
                if key == "notes":
                    continue
                value = evidence[key]
                if isinstance(value, str):
                    as_str(value, label=key)
                elif isinstance(value, (list, tuple)):
                    require(len(value) >= 1, f"{key} empty")
                else:
                    require(value is not None, f"{key} required")
        self.results[item_id] = {
            "result": result,
            "evidence": dict(evidence),
            "notes": notes,
        }

    def mark_all_not_run(self, *, reason: str) -> None:
        reason = as_str(reason, label="reason")
        for item_id in sorted(PROCEDURE_IDS):
            self.record(
                item_id,
                result="not_run",
                evidence={"notes": reason},
            )

    def to_acceptance_session(self) -> AcceptanceSession:
        require(self.release_sha, "begin() required before export")
        require(set(self.results) == FUNCTIONAL_IDS, "all procedures must be recorded")
        session = AcceptanceSession(isolation_authorized=self.isolation_authorized)
        for item_id in sorted(FUNCTIONAL_IDS):
            row = self.results[item_id]
            session.record_functional(
                item_id,
                result=row["result"],
                evidence=as_str(row["notes"], label="notes"),
            )
        return session
