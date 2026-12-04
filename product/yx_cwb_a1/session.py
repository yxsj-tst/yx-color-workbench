"""§2 acceptance session. Fail-closed; never invents OBS pass."""

from __future__ import annotations

from dataclasses import dataclass, field

from .catalog import (
    ALLOWED_RESULT,
    ENGINEERING_IDS,
    FUNCTIONAL_IDS,
    NON_ACCEPTANCE_IDS,
)
from .protocol import ProtocolError, as_bool, as_str, require


@dataclass
class AcceptanceSession:
    isolation_authorized: bool = False
    functional: dict[str, dict] = field(default_factory=dict)
    engineering: dict[str, dict] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.isolation_authorized = as_bool(
            self.isolation_authorized, label="isolation_authorized"
        )

    def record_functional(self, item_id: str, *, result: str, evidence: str) -> None:
        item_id = as_str(item_id, label="item_id")
        require(item_id in FUNCTIONAL_IDS, "unknown functional item")
        require(item_id not in NON_ACCEPTANCE_IDS, "non-acceptance id forbidden")
        result = as_str(result, label="result")
        require(result in ALLOWED_RESULT, "invalid result")
        evidence = as_str(evidence, label="evidence")
        if result == "pass" and not self.isolation_authorized:
            raise ProtocolError("functional pass requires isolation_authorized")
        self.functional[item_id] = {"result": result, "evidence": evidence}

    def record_engineering(self, item_id: str, *, result: str, evidence: str) -> None:
        item_id = as_str(item_id, label="item_id")
        require(item_id in ENGINEERING_IDS, "unknown engineering item")
        result = as_str(result, label="result")
        require(result in ALLOWED_RESULT, "invalid result")
        evidence = as_str(evidence, label="evidence")
        self.engineering[item_id] = {"result": result, "evidence": evidence}

    def import_engineering_report(self, report: dict) -> None:
        require(isinstance(report, dict) and report.get("section") == "2.2", "bad engineering report")
        items = report.get("items")
        require(isinstance(items, dict), "engineering items required")
        for item_id, payload in items.items():
            require(isinstance(payload, dict), "bad engineering item")
            self.record_engineering(
                item_id,
                result=as_str(payload.get("result"), label="result"),
                evidence=as_str(payload.get("reason", "report"), label="evidence"),
            )

    def reject_non_acceptance_as_pass(self, item_id: str) -> None:
        item_id = as_str(item_id, label="item_id")
        require(item_id in NON_ACCEPTANCE_IDS, "not a non-acceptance id")
        raise ProtocolError("non-acceptance item cannot count as pass evidence")

    def verdict(self) -> dict:
        missing_f = sorted(FUNCTIONAL_IDS - set(self.functional))
        missing_e = sorted(ENGINEERING_IDS - set(self.engineering))
        if missing_f or missing_e:
            return {
                "status": "incomplete",
                "reason": "missing_items",
                "missing_functional": missing_f,
                "missing_engineering": missing_e,
                "isolation_authorized": self.isolation_authorized,
                "isolation_pass": False,
                "customer_install_authorized": False,
            }

        f_fail = sorted(i for i, row in self.functional.items() if row["result"] == "fail")
        e_fail = sorted(i for i, row in self.engineering.items() if row["result"] == "fail")
        if f_fail or e_fail:
            return {
                "status": "fail",
                "reason": "item_failed",
                "failed_functional": f_fail,
                "failed_engineering": e_fail,
                "isolation_authorized": self.isolation_authorized,
                "isolation_pass": False,
                "customer_install_authorized": False,
            }

        e_all = all(row["result"] == "pass" for row in self.engineering.values())
        f_all_pass = all(row["result"] == "pass" for row in self.functional.values())
        f_any_not_run = any(row["result"] == "not_run" for row in self.functional.values())

        if e_all and f_all_pass and self.isolation_authorized:
            return {
                "status": "isolation_pass",
                "reason": "ok",
                "isolation_authorized": True,
                "isolation_pass": True,
                "customer_install_authorized": False,
            }

        if e_all and f_any_not_run:
            return {
                "status": "engineering_ready",
                "reason": "functional_not_run",
                "isolation_authorized": self.isolation_authorized,
                "isolation_pass": False,
                "customer_install_authorized": False,
            }

        return {
            "status": "incomplete",
            "reason": "functional_incomplete",
            "isolation_authorized": self.isolation_authorized,
            "isolation_pass": False,
            "customer_install_authorized": False,
        }
