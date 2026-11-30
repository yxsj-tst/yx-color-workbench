"""Verify saved debugger evidence, without starting or attaching to OBS."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "review/runtime-private"
a = (root / "recovery-33-debugA4-checkpoint/interrupted.debug.txt").read_text()
bdir = root / "recovery-33-debugB1-checkpoint"
b = (bdir / "interrupted.debug.txt").read_text()
assert "code=c0000005 first=1" in a and "code=c0000005 first=0" in a
assert "module=Qt6Gui offset=132782" in a
assert "symbol=ExitProcess " in a and "symbol=LdrShutdownProcess " in a
assert "module=p4-context-probe" in a and "module=Qt6Widgets" in a
assert "launcher_return=3221225477" in a
assert "code=c0000005" not in b and "launcher_return=77" in b
result = json.loads((bdir / "result.json").read_text())
assert result["recovery_checks"] == 5 and result["applied_writes"] == 0
print("debugA4: first_and_second_chance=c0000005; Qt6Gui+132782; ExitProcess/LdrShutdownProcess/Qt_widgets_chain=present")
print("debugA4: exit=3221225477; recovery_matrix=not_run_due_to_expected_exit_assertion")
print("debugB1: access_violation=not_observed; exit=77; recovery=5/5; writes=0")
print("zero_thread_object_creator=unproven; debugger_changes_error_reporting_path")
