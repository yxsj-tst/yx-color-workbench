"""Read-only correlation of isolated exit experiments and Windows crash events."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1] / "review/runtime-private"
evidence = root / "exit-origin-evidence"
events = json.loads((evidence / "application-events.json").read_text(encoding="utf-8-sig"))
records = {}
for event in events:
    xml = ET.fromstring(event["xml"])
    fields = {node.attrib.get("Name"): node.text for node in xml.findall(".//{*}EventData/{*}Data")}
    records[int(fields["ProcessId"], 16)] = fields
children = json.loads((evidence / "children.json").read_text(encoding="utf-8-sig"))
for mode in ("A", "B"):
    for iteration in range(1, 4):
        label = f"exit{mode}{iteration}"
        case = root / f"recovery-33-{label}-checkpoint"
        observation = json.loads((case / "interrupted.exit.json").read_text(encoding="utf-8"))
        result = json.loads((case / "result.json").read_text(encoding="utf-8"))
        pid = observation["pid"]
        crash = records.get(pid)
        residues = [child for child in children if child["ParentProcessId"] == pid]
        assert observation["exit_code"] == 77 and result["applied_writes"] == 0
        if mode == "A":
            assert crash and crash["ModuleName"] == "Qt6Gui.dll"
            assert crash["ExceptionCode"].lower() == "c0000005"
            assert len(residues) == 1 and residues[0]["ThreadCount"] == 0
        else:
            assert not crash and not residues
        print(f"{label}: parent={pid}, event1000={bool(crash)}, "
              f"zero_thread_children={len(residues)}, recovery_writes=0")
print("origin=unproven; correlation=ExitProcess/Qt6Gui_access_violation/zero_thread_child")
