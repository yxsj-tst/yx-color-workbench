"""Export P7-ISOL-F04 authorized probe JSON from a case-machine run summary."""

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

SCHEMA = "yx-cwb.p7-isol-f04-authorized-probe.v1"
NOT_RUN_REASON = (
    "P7-ISOL-F04-PATH records F01–F04 only; F05 remains out of scope."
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
    f02_summary: dict | None,
    f03_summary: dict | None,
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    release_sha: str | None = None,
) -> dict:
    release_sha = release_sha or _git_sha()
    f04_result = summary.get("f04_result", "fail")
    if f04_result not in ("pass", "fail"):
        raise SystemExit(f"unexpected f04_result: {f04_result}")

    book = IsolationRunBook(isolation_authorized=True)
    obs_version = str(summary.get("obs_version", "30.1.2"))
    book.begin(release_sha=release_sha, obs_version=obs_version)

    def _carry_f01() -> None:
        if f01_summary is not None:
            f01_result = f01_summary.get("f01_result", "fail")
            if f01_result not in ("pass", "fail"):
                raise SystemExit(f"unexpected f01_result: {f01_result}")
            book.record(
                "F01",
                result=f01_result,
                evidence={
                    "notes": "Carried from prior F01 case-machine path; not re-run on this knife.",
                    "obs_version": str(f01_summary.get("obs_version", obs_version)),
                    "binding_id": str(f01_summary.get("binding_id", "")),
                },
            )
        else:
            book.record(
                "F01",
                result="not_run",
                evidence={"notes": "No --f01-summary supplied; F01 not re-recorded on F04 knife."},
            )

    def _carry_f02() -> None:
        if f02_summary is not None:
            f02_result = f02_summary.get("f02_result", "fail")
            if f02_result not in ("pass", "fail"):
                raise SystemExit(f"unexpected f02_result: {f02_result}")
            phases_f02 = f02_summary.get("phases", {})
            book.record(
                "F02",
                result=f02_result,
                evidence={
                    "notes": (
                        "Carried from prior F02 case-machine path; not re-run on this knife. "
                        f"disconnect={phases_f02.get('disconnect_reject', {}).get('reason', '?')}"
                    ),
                    "obs_version": str(f02_summary.get("obs_version", obs_version)),
                    "event_log_ref": str(f02_summary.get("event_log_ref", "")),
                },
            )
        else:
            book.record(
                "F02",
                result="not_run",
                evidence={"notes": "No --f02-summary supplied; F02 not re-recorded on F04 knife."},
            )

    def _carry_f03() -> None:
        if f03_summary is not None:
            f03_result = f03_summary.get("f03_result", "fail")
            if f03_result not in ("pass", "fail"):
                raise SystemExit(f"unexpected f03_result: {f03_result}")
            phases_f03 = f03_summary.get("phases", {})
            nf = phases_f03.get("observe_no_frame_reason", {})
            book.record(
                "F03",
                result=f03_result,
                evidence={
                    "notes": (
                        "Carried from prior F03 case-machine path; not re-run on this knife. "
                        f"no_frame={nf.get('reason', '?')}"
                    ),
                    "preview_mode": str(nf.get("preview_mode", "graded")),
                    "capture_id_or_reason": str(nf.get("reason", "carried")),
                    "obs_version": str(f03_summary.get("obs_version", obs_version)),
                    "event_log_ref": str(f03_summary.get("event_log_ref", "")),
                },
            )
        else:
            book.record(
                "F03",
                result="not_run",
                evidence={"notes": "No --f03-summary supplied; F03 not re-recorded on F04 knife."},
            )

    _carry_f01()
    _carry_f02()
    _carry_f03()

    negative_codes = summary.get("negative_codes")
    if not isinstance(negative_codes, list) or len(negative_codes) < 1:
        raise SystemExit("summary negative_codes must be a non-empty list for F04 export")

    book.record(
        "F04",
        result=f04_result,
        evidence={
            "notes": str(summary.get("notes", "backup_restore_b01_b06 on case machine")),
            "backup_sha256": str(summary.get("backup_sha256", "")),
            "negative_codes": list(negative_codes),
        },
    )
    book.record("F05", result="not_run", evidence={"notes": NOT_RUN_REASON})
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
        "generated_by": "tools/export_p7_isol_f04_result.py",
        "release_sha": release_sha,
        "run_summary": summary,
        "f01_summary": f01_summary,
        "f02_summary": f02_summary,
        "f03_summary": f03_summary,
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
    p.add_argument("--f02-summary", type=Path, default=None)
    p.add_argument("--f03-summary", type=Path, default=None)
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs/engineering/evidence/P7-ISOL-F04-authorized-probe.json",
    )
    p.add_argument("--portable-ci-ok", action="store_true")
    p.add_argument("--windows-ci-ok", action="store_true")
    p.add_argument("--release-sha", default=None)
    args = p.parse_args()
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    f01_summary = None
    f02_summary = None
    f03_summary = None
    if args.f01_summary is not None:
        f01_summary = json.loads(args.f01_summary.read_text(encoding="utf-8"))
    if args.f02_summary is not None:
        f02_summary = json.loads(args.f02_summary.read_text(encoding="utf-8"))
    if args.f03_summary is not None:
        f03_summary = json.loads(args.f03_summary.read_text(encoding="utf-8"))
    report = build_report(
        summary,
        f01_summary=f01_summary,
        f02_summary=f02_summary,
        f03_summary=f03_summary,
        portable_ci_ok=args.portable_ci_ok,
        windows_ci_ok=args.windows_ci_ok,
        release_sha=args.release_sha,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {args.out}; f04={report['runbook_results']['F04']['result']}; "
        f"f03={report['runbook_results']['F03']['result']}; "
        f"f02={report['runbook_results']['F02']['result']}; "
        f"f01={report['runbook_results']['F01']['result']}; "
        f"isolation_pass={report['isolation_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())