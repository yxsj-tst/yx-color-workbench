"""Frozen docs/119 §2 acceptance catalog. Not a pass claim."""

from __future__ import annotations

# docs/119 §2.1 — require isolation OBS authorization to mark pass.
FUNCTIONAL_ITEMS: tuple[tuple[str, str], ...] = (
    ("F01", "target_signal_grade_save_survive_kill"),
    ("F02", "disconnect_switch_reconnect_gate"),
    ("F03", "preview_f04_semantics"),
    ("F04", "backup_restore_b01_b06"),
    ("F05", "install_upgrade_rollback_isolation"),
)

# docs/119 §2.2 — engineering; can be evaluated without OBS.
ENGINEERING_ITEMS: tuple[tuple[str, str], ...] = (
    ("E01", "ci_portable_windows_bound"),
    ("E02", "no_runtime_private_or_secrets_in_tree"),
    ("E03", "artifact_sha256_inventory_complete"),
)

# docs/119 §2.3 — must never count as acceptance pass evidence.
NON_ACCEPTANCE_ITEMS: tuple[tuple[str, str], ...] = (
    ("N01", "f05_t2_numbers_as_product_perf"),
    ("N02", "wireframe_only_without_isolation_obs"),
    ("N03", "synthetic_vectors_as_real_log_hlg"),
)

FUNCTIONAL_IDS = frozenset(item_id for item_id, _ in FUNCTIONAL_ITEMS)
ENGINEERING_IDS = frozenset(item_id for item_id, _ in ENGINEERING_ITEMS)
NON_ACCEPTANCE_IDS = frozenset(item_id for item_id, _ in NON_ACCEPTANCE_ITEMS)

ALLOWED_RESULT = frozenset({"pass", "fail", "not_run"})

# Paths that must not appear in a release tree (aligned with tools/ci/repo_checks.py).
FORBIDDEN_TREE_PREFIXES: tuple[str, ...] = (
    "review/runtime-private/",
    "review/intake/private/",
    ".ci-deps/",
    ".ci-output/",
)

# Product slices that must be present for §1→§2 handoff inventory.
REQUIRED_PRODUCT_PACKAGES: tuple[str, ...] = (
    "yx_cwb_s1",
    "yx_cwb_s2",
    "yx_cwb_s3",
    "yx_cwb_s4",
    "yx_cwb_s5",
    "yx_cwb_s6",
)
