"""Run S4P OBS producer + UI live on portable OBS 30 and 33; aggregate honest E2E summary.

Does not claim isolation_pass, F01-F05, customer install, or signing.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SUMMARY = REPO / "docs" / "engineering" / "evidence" / "P7-UI-S8-dual-e2e-summary.json"
VERSIONS = ("30", "33")


def run_one(script: str, version: str) -> dict:
    completed = subprocess.run(
        [sys.executable, str(REPO / "tools" / script), version],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        check=False,
    )
    text = (completed.stdout or "").strip()
    payload = None
    start = text.find("{")
    if start >= 0:
        try:
            payload, _ = json.JSONDecoder().raw_decode(text[start:])
        except json.JSONDecodeError:
            payload = None
    if payload is None:
        payload = {
            "status": "unavailable",
            "reason": "no_json_stdout",
            "exit": completed.returncode,
            "stderr": (completed.stderr or "")[:500],
        }
    payload = dict(payload)
    payload["exit"] = completed.returncode
    payload["script"] = script
    payload["version"] = version
    return payload


def ok_producer(p: dict) -> bool:
    return (
        p.get("status") == "pass"
        and p.get("module_ready") is True
        and p.get("obs_producer") is True
        and int(p.get("frame_count") or 0) >= 1
    )


def ok_ui_live(p: dict) -> bool:
    claims = p.get("claims") or {}
    return (
        p.get("status") == "pass"
        and p.get("shared_texture_wired") is True
        and p.get("obs_producer") is True
        and claims.get("shared_texture_obs_producer") is True
        and claims.get("shared_texture_wired") is True
        and claims.get("isolation_pass") is False
        and p.get("isolation_pass") is False
    )


def main() -> int:
    results: dict[str, dict] = {}
    for version in VERSIONS:
        producer = run_one("run_s4p_obs_producer.py", version)
        ui_live = run_one("run_s4p_obs_ui_live.py", version)
        results[version] = {
            "producer": producer,
            "ui_live": ui_live,
            "producer_ok": ok_producer(producer),
            "ui_live_ok": ok_ui_live(ui_live),
            "pass": ok_producer(producer) and ok_ui_live(ui_live),
        }

    all_pass = all(row["pass"] for row in results.values())
    summary = {
        "schema": "yx-cwb.p7-ui-s8.dual-e2e.summary.v1",
        "status": "pass" if all_pass else "fail",
        "versions": list(VERSIONS),
        "results": results,
        "isolation_pass": False,
        "customer_install_authorized": False,
        "note": (
            "Dual-host OBS→UI live E2E on portable 30/33; "
            "does not constitute isolation_pass, F01-F05, signing, or customer install."
        ),
    }
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
