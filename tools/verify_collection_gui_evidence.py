"""Verify actual GUI traces/snapshots without changing OBS or its files."""
from __future__ import annotations

import json
from pathlib import Path

from prototype_context_inventory import inventory
from verify_frontend_probe_evidence import read_trace


ROOT = Path(__file__).resolve().parents[1] / "review/runtime-private"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def context(payload: dict) -> str:
    return payload["modules"]["yx_p4_context"]["obs_context_id"]


def main() -> None:
    for short, version, host in (("30", "30.0.0", ROOT), ("33", "33.0.3", ROOT / "obs-33.0.3")):
        trace = read_trace(f"frontend-{short}-gui.tsv")
        assert trace[0]["detail"] == version and trace[-1]["kind"] == "module_unload"
        original_id = next(e["context"] for e in trace if e["kind"] == "preload")
        renamed = load(ROOT / f"gui-{short}-renamed-snapshot.json")
        duplicate = load(ROOT / f"gui-{short}-duplicate-snapshot.json")
        imported = load(ROOT / f"gui-{short}-imported-snapshot.json")
        assert context(renamed) == original_id, "rename_changed_context"
        assert context(duplicate) == original_id, "duplicate_observation_changed"
        assert context(imported) == original_id, "import_observation_changed"
        assert imported["sources"][0]["uuid"] == renamed["sources"][0]["uuid"], "import_source_uuid_changed"
        assert any(e["detail"] == "COLLECTION_RENAMED" for e in trace)
        assert any(e["kind"] == "save_callback" and e["detail"] == "saving=false(load)" and
                   e["collection"] == "P4-A-Renamed 2" for e in trace), "imported_collection_not_loaded"
        observed = inventory(host / "config/obs-studio/basic/scenes")
        # Later interruption experiments intentionally retain additional copies.
        collision_files = observed["ambiguous_contexts"].get(original_id, [])
        assert {"P4A.json", "P4ARenamed_2.json", "P4Duplicate.json"} <= set(collision_files), "baseline_collision_not_found"
        source_changed = duplicate["sources"][0]["uuid"] != renamed["sources"][0]["uuid"]
        print(f"collection_gui: obs={version}, rename=preserved, duplicate_context=copied, import_context_and_source=copied")
        print(f"duplicate_saved_source_uuid_changed={str(source_changed).lower()}, baseline_ambiguous_files=3, current_ambiguous_files={len(collision_files)}, auto_match=blocked_by_diagnostic")
    print("evidence=verified; production_context_identity=unresolved; p4_gate=not_passed")


if __name__ == "__main__":
    main()
