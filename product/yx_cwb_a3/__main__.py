"""CLI: python -B -m yx_cwb_a3 --release-sha ... --out report.json"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .export import export_engineering_ready, write_engineering_ready_report


def _git_tracked_paths(repo_root: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"git ls-files failed: {proc.stderr.strip()}")
    return [line.replace("\\", "/") for line in proc.stdout.splitlines() if line]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export docs/119 engineering_ready report (no OBS; no isolation_pass)."
    )
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--release-sha", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--portable-ci-ok", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--windows-ci-ok", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument(
        "--not-run-reason",
        default="awaiting isolation OBS authorization",
    )
    parser.add_argument("--obs-version", default="not_run")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    tracked = _git_tracked_paths(repo_root)
    report = export_engineering_ready(
        repo_root=repo_root,
        release_sha=args.release_sha,
        tracked_paths=tracked,
        portable_ci_ok=args.portable_ci_ok,
        windows_ci_ok=args.windows_ci_ok,
        not_run_reason=args.not_run_reason,
        obs_version=args.obs_version,
    )
    write_engineering_ready_report(args.out, report)
    print(
        f"wrote {args.out} status={report['verdict']['status']} "
        f"isolation_pass={report['isolation_pass']} "
        f"customer_install_authorized={report['customer_install_authorized']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
