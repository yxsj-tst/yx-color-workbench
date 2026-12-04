"""Export engineering_ready reports. Never starts OBS; never claims isolation_pass."""

from __future__ import annotations

import json
from pathlib import Path

from yx_cwb_a1.engineering import evaluate_engineering
from yx_cwb_a2.runbook import IsolationRunBook

from .packages import ACCEPTANCE_PACKAGES, build_acceptance_inventory
from .protocol import ProtocolError, as_bool, as_str, require

SCHEMA = "yx-cwb.engineering-ready.v1"


def export_engineering_ready(
    *,
    repo_root: Path,
    release_sha: str,
    tracked_paths: list[str],
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    not_run_reason: str = "awaiting isolation OBS authorization",
    obs_version: str = "not_run",
) -> dict:
    """Build a fail-closed engineering_ready report.

    Always runs with isolation_authorized=false. Functional items are recorded
    as not_run via A2. This path cannot emit isolation_pass or customer install.
    """
    require(isinstance(repo_root, Path), "repo_root must be Path")
    require(repo_root.is_dir(), "repo_root missing")
    release_sha = as_str(release_sha, label="release_sha")
    require(len(release_sha) >= 7, "release_sha too short")
    require(isinstance(tracked_paths, list), "tracked_paths must be list")
    portable = as_bool(portable_ci_ok, label="portable_ci_ok")
    windows = as_bool(windows_ci_ok, label="windows_ci_ok")
    not_run_reason = as_str(not_run_reason, label="not_run_reason")
    obs_version = as_str(obs_version, label="obs_version")

    acceptance_inventory = build_acceptance_inventory(repo_root)

    book = IsolationRunBook(isolation_authorized=False)
    book.begin(release_sha=release_sha, obs_version=obs_version)
    book.mark_all_not_run(reason=not_run_reason)
    session = book.to_acceptance_session()

    eng = evaluate_engineering(
        tracked_paths=tracked_paths,
        repo_root=repo_root,
        portable_ci_ok=portable,
        windows_ci_ok=windows,
        release_sha=release_sha,
    )
    session.import_engineering_report(eng)
    verdict = session.verdict()

    require(verdict.get("status") == "engineering_ready", "export requires engineering_ready")
    require(verdict.get("isolation_pass") is False, "isolation_pass must be false")
    require(
        verdict.get("customer_install_authorized") is False,
        "customer_install_authorized must be false",
    )
    require(verdict.get("isolation_authorized") is False, "isolation must stay unauthorized")

    report = {
        "schema": SCHEMA,
        "generated_by": "yx_cwb_a3",
        "release_sha": release_sha,
        "obs_version": obs_version,
        "not_run_reason": not_run_reason,
        "isolation_authorized": False,
        "isolation_pass": False,
        "customer_install_authorized": False,
        "acceptance_packages": list(ACCEPTANCE_PACKAGES),
        "acceptance_inventory": acceptance_inventory,
        "engineering_report": eng,
        "functional": dict(session.functional),
        "engineering": dict(session.engineering),
        "verdict": verdict,
    }
    # Hard belt: never allow a caller to mutate flags after build via shared refs.
    return json.loads(json.dumps(report))


def write_engineering_ready_report(path: Path, report: dict) -> None:
    require(isinstance(path, Path), "path must be Path")
    require(isinstance(report, dict), "report must be dict")
    require(report.get("schema") == SCHEMA, "bad report schema")
    require(report.get("isolation_pass") is False, "refusing to write isolation_pass")
    require(
        report.get("customer_install_authorized") is False,
        "refusing to write customer install auth",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
