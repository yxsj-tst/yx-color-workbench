"""Frozen signing-vendor *candidates* (docs/119 §6.3). Not a purchase or selection."""

from __future__ import annotations

# Kind-level shortlist only. Owner must authorize a later slice to pick one id.
# No certificate is bought, installed, or used here.
CANDIDATES: tuple[dict[str, str], ...] = (
    {
        "id": "C01",
        "kind": "windows_authenticode_ev",
        "label": "Windows Authenticode EV (public CA)",
        "status": "candidate",
    },
    {
        "id": "C02",
        "kind": "windows_authenticode_ov",
        "label": "Windows Authenticode OV (public CA)",
        "status": "candidate",
    },
    {
        "id": "C03",
        "kind": "cloud_hsm_signing_service",
        "label": "Cloud/HSM-backed code signing service",
        "status": "candidate",
    },
)

CANDIDATE_IDS = frozenset(item["id"] for item in CANDIDATES)

# Owner selection stays unset in this G1 slice. A later authorized task may set it.
OWNER_SELECTED_VENDOR_ID: str | None = None

SELECTION_CRITERIA: tuple[str, ...] = (
    "windows_authenticode_compatible",
    "supports_obs_plugin_and_workbench_artifacts",
    "allows_sha256_inventory_binding",
    "no_customer_machine_until_signed",
    "purchase_and_install_need_separate_authorization",
)
