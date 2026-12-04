"""Export an authorized isolation OBS host-probe report.

Owner may authorize fill-in; this script still refuses isolation_pass when
F01–F05 remain not_run because the product E2E path is not wired yet.
Never starts OBS UI automation and never claims customer install.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a1.engineering import evaluate_engineering  # noqa: E402
from yx_cwb_a2.runbook import IsolationRunBook  # noqa: E402

SCHEMA = "yx-cwb.authorized-isolation-probe.v1"
DEFAULT_REASON = (
    "Owner authorized isolation OBS fill-in 2026-12-04; host OBS Studio 30.1.2 "
    "present. F01-F05 product E2E not yet runnable: no Qt workbench UI, no live "
    "grade-save-kill path against product filter, no signed install artifacts for "
    "F05. Procedures remain not_run; isolation_pass stays false."
)


def _git_sha() -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()


def _tracked_paths() -> list[str]:
    out = subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT
    )
    return [p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p]


def _probe_obs(exe: Path) -> dict:
    if not exe.is_file():
        raise SystemExit(f"obs exe missing: {exe}")
    raw = exe.read_bytes()
    version = subprocess.check_output([str(exe), "--version"], text=True).strip()
    return {
        "exe": str(exe),
        "version_line": version,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def build_report(
    *,
    obs_exe: Path,
    not_run_reason: str,
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    release_sha: str | None = None,
) -> dict:
    release_sha = release_sha or _git_sha()
    host = _probe_obs(obs_exe)
    obs_version = "30.1.2"
    if "30.1.2" not in host["version_line"]:
        raise SystemExit(f"unexpected OBS version line: {host['version_line']}")

    book = IsolationRunBook(isolation_authorized=True)
    book.begin(release_sha=release_sha, obs_version=obs_version)
    book.mark_all_not_run(reason=not_run_reason)
    session = book.to_acceptance_session()

    eng = evaluate_engineering(
        tracked_paths=_tracked_paths(),
        repo_root=ROOT,
        portable_ci_ok=portable_ci_ok,
        windows_ci_ok=windows_ci_ok,
        release_sha=release_sha,
    )
    session.import_engineering_report(eng)
    verdict = session.verdict()

    if verdict.get("isolation_pass") is not False:
        raise SystemExit("refusing to emit isolation_pass")
    if verdict.get("customer_install_authorized") is not False:
        raise SystemExit("refusing customer install authorization")
    if verdict.get("status") != "engineering_ready":
        raise SystemExit(f"expected engineering_ready, got {verdict}")
    if verdict.get("isolation_authorized") is not True:
        raise SystemExit("expected isolation_authorized true")

    return {
        "schema": SCHEMA,
        "generated_by": "tools/export_authorized_isolation_probe.py",
        "release_sha": release_sha,
        "authorization": {
            "owner": "1997deng-alt",
            "granted_utc_date": "2026-12-04",
            "scope": "isolation_OBS_fill_in_probe_and_runbook_recording",
            "not_granted": [
                "isolation_pass",
                "customer_install",
                "signing_vendor_purchase",
            ],
        },
        "host_obs": host,
        "obs_version": obs_version,
        "isolation_authorized": True,
        "isolation_pass": False,
        "customer_install_authorized": False,
        "not_run_reason": not_run_reason,
        "functional": dict(session.functional),
        "engineering": dict(session.engineering),
        "runbook_results": dict(book.results),
        "engineering_report": eng,
        "verdict": verdict,
        "blockers": [
            "Qt workbench UI not implemented (ADR 0008 accepted only)",
            "No live product grade-save-kill path for F01",
            "No live reconnect write-gate demo for F02",
            "No product preview consumer wired for F03",
            "Backup/restore E2E against isolation OBS not executed for F04",
            "No signed install artifacts for F05",
        ],
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--obs-exe",
        type=Path,
        default=Path(r"C:\Program Files\obs-studio\bin\64bit\obs64.exe"),
    )
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--not-run-reason", default=DEFAULT_REASON)
    p.add_argument("--portable-ci-ok", action="store_true")
    p.add_argument("--windows-ci-ok", action="store_true")
    p.add_argument(
        "--release-sha",
        default=None,
        help="Pin release_sha (default: current HEAD). Use feature tip to avoid evidence self-hash churn.",
    )
    args = p.parse_args()
    report = build_report(
        obs_exe=args.obs_exe,
        not_run_reason=args.not_run_reason,
        portable_ci_ok=args.portable_ci_ok,
        windows_ci_ok=args.windows_ci_ok,
        release_sha=args.release_sha,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {args.out}; status={report['verdict']['status']}; "
        f"isolation_authorized={report['isolation_authorized']}; "
        f"isolation_pass={report['isolation_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
