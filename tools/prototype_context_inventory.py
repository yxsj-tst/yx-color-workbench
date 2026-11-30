"""Read-only P4 inventory: spot copied context metadata in known scratch collections.

This is a diagnostic gate candidate, not a complete provenance/authentication scheme.
Exit 2 indicates ambiguity; exit 0 indicates no duplicate metadata was observed.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path


def inventory(directory: Path) -> dict:
    groups = defaultdict(list)
    missing = []
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        context = payload.get("modules", {}).get("yx_p4_context", {}).get("obs_context_id")
        if not context:
            missing.append(path.name)
            continue
        groups[context].append(path.name)
    collisions = {context: files for context, files in groups.items() if len(files) > 1}
    return {"registered_files": sum(map(len, groups.values())), "missing_metadata": missing,
            "ambiguous_contexts": collisions,
            "decision": "block_automatic_matching" if collisions else "no_duplicate_observed_not_identity_proof"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenes", type=Path, required=True)
    args = parser.parse_args()
    result = inventory(args.scenes)
    print(json.dumps(result, ensure_ascii=False))
    return 2 if result["ambiguous_contexts"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
