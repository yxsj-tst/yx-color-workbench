"""Read-only verification of fault and recovery artifacts from real OBS runs."""
from __future__ import annotations
import argparse

from run_context_gate_probe import ROOT, digest, load
from run_registration_recovery_probe import CASES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminate-run", help="label for new OBS 30/33 TerminateProcess matrices")
    args = parser.parse_args()
    hashes = set()
    runs = (("30", args.terminate_run), ("33", args.terminate_run)) if args.terminate_run else (("30", "matrix1"), ("33", "matrix2"))
    for version, run in runs:
        summary = load(ROOT / f"recovery-{version}-{run}-all-summary.json")
        assert summary["cases_passed"] == 8 and summary["recovery_checks_passed"] == 40
        assert {result["case"] for result in summary["results"]} == set(CASES)
        for result in summary["results"]:
            directory = ROOT / f"recovery-{version}-{run}-{result['case']}"
            interrupted = (directory / "interrupted.tsv").read_text(encoding="utf-8-sig")
            recovered = (directory / "recovery.tsv").read_text(encoding="utf-8-sig")
            assert result["injected_exit"] == 77 and "\tmodule_unload\t" not in interrupted
            if args.terminate_run:
                assert result["interrupt_mode"] == "terminate" and not result["debug_launch"]
                for name, code in (("interrupted", 77), ("recovery", 0)):
                    observed = load(directory / f"{name}.exit.json")
                    assert observed["exit_code"] == code
                    assert observed["mode"] == "terminate"
                    for sample in observed["observations"]:
                        assert not sample["pid_state"]["present"]
                        assert not sample["direct_children"]
                        assert sample["dll_exclusive_read_winerror"] == 0
            assert "\tfault_injection\t" in interrupted
            assert "\trecovery_summary\tpassed=5 failed=0 applied=0\t" in recovered
            assert "\twrite_applied\t" not in recovered
            assert f"\trecovery_status\t{result['status']}\t" in recovered
            assert result["applied_writes"] == 0
            assert all(result[key] for key in ("source_state_preserved", "context_preserved", "evidence_preserved", "other_collections_preserved"))
            assert digest(directory / "interrupted.tsv") == result["interrupted_trace_sha256"]
            assert digest(directory / "recovery.tsv") == result["recovery_trace_sha256"]
            hashes.add(result["dll_sha256"])
        print(f"registration_recovery: obs={version}, cases=8/8, checks=40/40, writes=0, source_and_evidence=preserved")
    assert len(hashes) == 1
    print(f"same_dll_sha256={hashes.pop()}")
    if args.terminate_run:
        postcheck = load(ROOT / f"{args.terminate_run}-postcheck.json")
        assert postcheck["host_count"] == 32
        assert postcheck["matched_event1000_count"] == 0 and not postcheck["matched_processes"]
        print("fault_mode=self_TerminateProcess_77_not_power_loss; sampled_processes=absent; dll_exclusive_read=passed; dll_overwrite=unverified")
        print("postcheck: hosts=32, matching_processes=0, matching_event1000=0_in_recorded_window")
    else:
        print("fault_mode=process_exit_77_not_power_loss; obs33_exit_resource_cleanup=unresolved")


if __name__ == "__main__":
    main()
