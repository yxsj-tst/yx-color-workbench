"""Check captured real frontend traces and saved scratch collections (no OBS writes)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "review" / "runtime-private"


def read_trace(name: str) -> list[dict]:
    result = []
    for line in (ROOT / name).read_text(encoding="utf-8-sig").splitlines():
        seq, kind, detail, context, collection = line.split("\t")
        result.append({"seq": int(seq), "kind": kind, "detail": detail,
                       "context": context.removeprefix("context="),
                       "collection": collection.removeprefix("collection=")})
    assert [entry["seq"] for entry in result] == list(range(1, len(result) + 1)), "incomplete_or_appended_trace"
    return result


def main() -> None:
    hashes = []
    for version, root, log, restart, plugin in (
        ("30.0.0", ROOT, "frontend-30-clean.tsv", "frontend-30-restart.tsv",
         ROOT / "obs-plugins/64bit/p4-context-probe.dll"),
        ("33.0.3", ROOT / "obs-33.0.3", "frontend-33-final.tsv", "frontend-33-restart.tsv",
         ROOT / "obs-33.0.3/plugins/p4-context-probe/p4-context-probe.dll"),
    ):
        trace, restarted = read_trace(log), read_trace(restart)
        assert trace[0]["kind"] == "module_load" and trace[0]["detail"] == version
        assert any(e["detail"] == "add_collection=true" for e in trace), "new_collection_not_created"
        assert not any(e["detail"] == "add_collection=false" for e in trace), "creation_failed"
        assert trace[-1]["kind"] == restarted[-1]["kind"] == "module_unload", "unload_not_observed"
        assert all(any(e["detail"] == "EXIT" for e in entries) for entries in (trace, restarted))
        scenes = root / "config/obs-studio/basic/scenes"
        # Fixture locators may change after the separate native rename experiment.
        # Name lookup here locates test evidence only, never authorizes a binding.
        fixture_a = [json.loads(path.read_text(encoding="utf-8-sig"))
                     for path in scenes.glob("*.json")]
        fixture_a = [item for item in fixture_a if item.get("name") == "P4-A"]
        assert len(fixture_a) == 1, "initial_fixture_not_unique"
        a = fixture_a[0]
        b = json.loads((scenes / "P4B.json").read_text(encoding="utf-8-sig"))
        a_id = a["modules"]["yx_p4_context"]["obs_context_id"]
        b_id = b["modules"]["yx_p4_context"]["obs_context_id"]
        assert a_id and b_id and a_id != b_id, "new_collection_inherited_context"
        saved_a = [e for e in trace if e["kind"] == "save_callback" and
                   e["detail"] == "saving=true" and e["collection"] == "P4-A"]
        saved_b = [e for e in trace if e["kind"] == "save_callback" and
                   e["detail"] == "saving=true" and e["collection"] == "P4-B"]
        assert saved_a and all(e["context"] == a_id for e in saved_a), "a_context_changed"
        assert saved_b and all(e["context"] == b_id for e in saved_b), "b_context_changed"
        loaded = [e for e in restarted if e["kind"] == "preload" and e["detail"] == "existing_metadata"]
        assert loaded and all(e["context"] == a_id for e in loaded), "restart_context_not_restored"
        hashes.append(hashlib.sha256(plugin.read_bytes()).hexdigest())
        print(f"frontend_probe: obs={version}, new_collection=distinct, switch_back=preserved, restart=preserved, exit=unloaded")
    assert hashes[0] == hashes[1], "different_plugin_binaries"
    print(f"current_dual_deployment_dll_sha256={hashes[0]}")
    print("baseline_scope=new_save_switch_restart; gui_operations=see_verify_collection_gui_evidence")


if __name__ == "__main__":
    main()
