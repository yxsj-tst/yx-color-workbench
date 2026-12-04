"""Customer-delivery signing gate. Unsigned packages never enter customer machines."""

from __future__ import annotations

from typing import NoReturn

from .candidates import (
    CANDIDATE_IDS,
    CANDIDATES,
    OWNER_SELECTED_VENDOR_ID,
    SELECTION_CRITERIA,
)
from .protocol import ProtocolError, as_bool, as_str, require


def list_candidates() -> list[dict[str, str]]:
    return [dict(item) for item in CANDIDATES]


def selection_status() -> dict:
    selected = OWNER_SELECTED_VENDOR_ID
    return {
        "schema": "yx-cwb.signing-selection.v1",
        "candidates": list_candidates(),
        "criteria": list(SELECTION_CRITERIA),
        "owner_selected_vendor_id": selected,
        "owner_selection_complete": selected is not None,
        "customer_install_authorized": False,
        "purchase_authorized": False,
        "signing_performed": False,
    }


def require_owner_selection() -> str:
    selected = OWNER_SELECTED_VENDOR_ID
    require(selected is not None, "owner has not selected a signing vendor")
    selected = as_str(selected, label="owner_selected_vendor_id")
    require(selected in CANDIDATE_IDS, "selected vendor is not a recorded candidate")
    return selected


def assert_customer_artifact_allowed(
    *,
    artifact_signed: bool,
    vendor_id: object = None,
) -> NoReturn:
    """Fail-closed gate for customer-bound artifacts.

    This slice never authorizes customer install. Unsigned artifacts are
    rejected. Current OWNER_SELECTED_VENDOR_ID is None, so calls raise on
    missing selection before any delivery can proceed.
    """
    signed = as_bool(artifact_signed, label="artifact_signed")
    selected = require_owner_selection()
    if vendor_id is None:
        vendor_id = selected
    vendor_id = as_str(vendor_id, label="vendor_id")
    require(vendor_id == selected, "vendor_id must match owner selection")
    require(signed, "unsigned artifact cannot enter customer machines")
    # Belt: this G1 module never flips customer install on.
    raise ProtocolError(
        "customer install remains unauthorized in A4; signing gate passed structure only"
    )


def evaluate_customer_delivery(
    *,
    artifact_signed: bool,
    vendor_id: object | None = None,
) -> dict:
    """Return a structured refusal/pass preview without authorizing install."""
    status = selection_status()
    signed = as_bool(artifact_signed, label="artifact_signed")
    result = {
        "artifact_signed": signed,
        "owner_selection_complete": status["owner_selection_complete"],
        "customer_delivery_allowed": False,
        "customer_install_authorized": False,
        "reason": "owner_selection_missing",
    }
    if not status["owner_selection_complete"]:
        return result
    selected = status["owner_selected_vendor_id"]
    if vendor_id is None:
        vendor_id = selected
    try:
        vendor_id = as_str(vendor_id, label="vendor_id")
    except ProtocolError:
        result["reason"] = "invalid_vendor_id"
        return result
    if vendor_id != selected:
        result["reason"] = "vendor_mismatch"
        return result
    if not signed:
        result["reason"] = "unsigned_forbidden"
        return result
    # Selection + signature still do not authorize customer install in A4.
    result["reason"] = "customer_install_not_authorized_in_a4"
    return result
