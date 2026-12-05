"""Export P7-ISOL-F01 authorized probe JSON from a case-machine run summary."""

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

SCHEMA = "yx-cwb.p7-isol-f01-authorized-probe.v1"
NOT_RUN_REASON = (
    "P7-ISOL-F01-PATH records F01 only; F02–F05 remain out of scope on this knife."
)


def _git_sha() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()


def _tracked_paths() -> list[str]:
    out = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    return [p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p]


def build_report(
    summary: dict,
    *,
    portable_ci_ok: bool,
    windows_ci_ok: bool,
    release_sha: str | None = None,
) -> dict:
    release_sha = release_sha or _git_sha()
    f01_result = summary.get("f01_result", "fail")
    if f01_result not in ("pass", "fail"):
        raise SystemExit(f"unexpected f01_result: {f01_result}")

    book = IsolationRunBook(isolation_authorized=True)
    obs_version = str(summary.get("obs_version", "30.1.2"))
    book.begin(release_sha=release_sha, obs_version=obs_version)
    book.record(
        "F01",
        result=f01_result,
        evidence={
            "notes": (
                "Product runtime grade commit + workbench kill; "
                f"readback={'ok' if summary.get('readback', {}).get('matches_commit') else 'fail'}"
            ),
            "obs_version": obs_version,
            "binding_id": str(summary.get("binding_id", "")),
            "grade_state_sha256": str(summary.get("grade_state_sha256", "")),
            "commit_outcome": str(summary.get("commit", {}).get("outcome", "")),
        },
    )
    for item_id in ("F02", "F03", "F04", "F05"):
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
        "generated_by": "tools/export_p7_isol_f01_result.py",
        "release_sha": release_sha,
        "run_summary": summary,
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
    p.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs/engineering/evidence/P7-ISOL-F01-authorized-probe.json",
    )
    p.add_argument("--portable-ci-ok", action="store_true")
    p.add_argument("--windows-ci-ok", action="store_true")
    p.add_argument("--release-sha", default=None)
    args = p.parse_args()
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    report = build_report(
        summary,
        portable_ci_ok=args.portable_ci_ok,
        windows_ci_ok=args.windows_ci_ok,
        release_sha=args.release_sha,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {args.out}; f01={report['runbook_results']['F01']['result']}; "
        f"isolation_pass={report['isolation_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())