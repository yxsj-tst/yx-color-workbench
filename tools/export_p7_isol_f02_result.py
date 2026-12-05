"""Export P7-ISOL-F02 authorized probe JSON from a case-machine run summary."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "product"))

from yx_cwb_a1.engineering import evaluate_engineering  # noqa: E402
from yx_cwb_a1.session import AcceptanceSession  # noqa: E402
from yx_cwb_a2.runbook import IsolationRunBook  # noqa: E402

SCHEMA = "yx-cwb.p7-isol-f02-authorized-probe.v1"
NOT_RUN_REASON = (
    "P7-ISOL-F02-PATH records F01 (carried) and F02 only; F03–F05 remain out of scope."
)


def _git_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def _tracked_paths() -> list[str]:
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p]


def build_report(
    summary: dict,
    *,
    f01_summary: dict | None,
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    release_sha: str | None = None,
) -> dict:
    release_sha = release_sha or _git_sha()
    f02_result = summary.get("f02_result", "fail")
    if f02_result not in ("pass", "fail"):
        raise SystemExit(f"unexpected f02_result: {f02_result}")

    f01_result = "not_run"
    if f01_summary is not None:
        f01_result = f01_summary.get("f01_result", "fail")
        if f01_result not in ("pass", "fail"):
            raise SystemExit(f"unexpected f01_result: {f01_result}")

    book = IsolationRunBook(isolation_authorized=True)
    obs_version = str(summary.get("obs_version", "30.1.2"))
    book.begin(release_sha=release_sha, obs_version=obs_version)

    if f01_summary is not None:
        book.record(
            "F01",
            result=f01_result,
            evidence={
                "notes": (
                    "Carried from prior F01 case-machine path; not re-run on this knife."
                ),
                "obs_version": str(f01_summary.get("obs_version", obs_version)),
                "binding_id": str(f01_summary.get("binding_id", "")),
            },
        )
    else:
        book.record(
            "F01",
            result="not_run",
            evidence={"notes": "No --f01-summary supplied; F01 not re-recorded on F02 knife."},
        )

    phases = summary.get("phases", {})
    book.record(
        "F02",
        result=f02_result,
        evidence={
            "notes": (
                "Disconnect/switch write gate on product bridge + runtime path; "
                f"disconnect_reject={phases.get('disconnect_reject', {}).get('reason', '?')}; "
                f"reconnect_no_confirm={phases.get('reconnect_without_confirm', {}).get('reason', '?')}; "
                f"reconfirm_accept={phases.get('reconnect_reconfirm', {}).get('outcome', '?')}"
            ),
            "obs_version": obs_version,
            "event_log_ref": str(summary.get("event_log_ref", "")),
        },
    )
    for item_id in ("F03", "F04", "F05"):
        book.record(item_id, result="not_run", evidence={"notes": NOT_RUN_REASON})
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
        raise SystemExit("refusing isolation_pass=true")
    if summary.get("isolation_pass") is not False:
        raise SystemExit("summary must record isolation_pass=false")

    return {
        "schema": SCHEMA,
        "generated_by": "tools/export_p7_isol_f02_result.py",
        "release_sha": release_sha,
        "run_summary": summary,
        "f01_summary": f01_summary,
        "obs_version": obs_version,
        "isolation_authorized": True,
        "isolation_pass": False,
        "customer_install_authorized": False,
        "functional": dict(session.functional),
        "engineering": dict(session.engineering),
        "runbook_results": dict(book.results),
        "engineering_report": eng,
        "verdict": verdict,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--summary", type=Path, required=True)
    p.add_argument("--f01-summary", type=Path, default=None)
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs/engineering/evidence/P7-ISOL-F02-authorized-probe.json",
    )
    p.add_argument("--portable-ci-ok", action="store_true")
    p.add_argument("--windows-ci-ok", action="store_true")
    p.add_argument("--release-sha", default=None)
    args = p.parse_args()
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    f01_summary = None
    if args.f01_summary is not None:
        f01_summary = json.loads(args.f01_summary.read_text(encoding="utf-8"))
    report = build_report(
        summary,
        f01_summary=f01_summary,
        portable_ci_ok=args.portable_ci_ok,
        windows_ci_ok=args.windows_ci_ok,
        release_sha=args.release_sha,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {args.out}; f02={report['runbook_results']['F02']['result']}; "
        f"f01={report['runbook_results']['F01']['result']}; isolation_pass={report['isolation_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())