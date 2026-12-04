"""manifest.json validation for delivery-backup.v0."""

from __future__ import annotations

from .protocol import ProtocolError, as_bool, as_int, as_str, exact_fields, require

FORMAT = "yx-color-workbench.delivery-backup.v0"
FORMAT_VERSION = 0
SUPPORTED_GRADE_STATE_SCHEMA = 0
SUPPORTED_BINDING_SCHEMA = 0

_ROOT = {
    "format",
    "format_version",
    "product_version",
    "schema_versions",
    "created_at_utc",
    "device_summary",
    "bindings",
    "resources",
    "compat",
    "flags",
}
_SCHEMA_VERSIONS = {"grade_state", "binding"}
_DEVICE = {"hostname_hash", "os", "obs_version"}
_BINDING = {
    "filter_instance_id",
    "source_uuid",
    "obs_context_id",
    "install_id",
    "display_name",
}
_RESOURCE = {"sha256", "role", "license", "required"}
_COMPAT = {"min_product_version", "max_product_version", "migrations"}
_FLAGS = {"includes_service_notes", "customer_safe"}
_LICENSES = frozenset({"customer-owned", "bundled-permitted"})


def validate_manifest(raw: dict) -> dict:
    exact_fields(raw, _ROOT, "manifest")
    require(raw["format"] == FORMAT, "unsupported backup format")
    as_int(raw["format_version"], label="format_version", minimum=0)
    require(raw["format_version"] == FORMAT_VERSION, "unsupported format_version")
    as_str(raw["product_version"], label="product_version")
    as_str(raw["created_at_utc"], label="created_at_utc")

    schemas = exact_fields(raw["schema_versions"], _SCHEMA_VERSIONS, "schema_versions")
    as_int(schemas["grade_state"], label="schema_versions.grade_state", minimum=0)
    as_int(schemas["binding"], label="schema_versions.binding", minimum=0)

    device = exact_fields(raw["device_summary"], _DEVICE, "device_summary")
    as_str(device["hostname_hash"], label="device_summary.hostname_hash")
    as_str(device["os"], label="device_summary.os")
    as_str(device["obs_version"], label="device_summary.obs_version")

    bindings = raw["bindings"]
    require(isinstance(bindings, list) and len(bindings) >= 1, "bindings must be non-empty list")
    seen_filters: set[str] = set()
    for i, item in enumerate(bindings):
        binding = exact_fields(item, _BINDING, f"bindings[{i}]")
        fid = as_str(binding["filter_instance_id"], label=f"bindings[{i}].filter_instance_id")
        require(fid not in seen_filters, "duplicate filter_instance_id")
        seen_filters.add(fid)
        as_str(binding["source_uuid"], label=f"bindings[{i}].source_uuid")
        as_str(binding["obs_context_id"], label=f"bindings[{i}].obs_context_id")
        as_str(binding["install_id"], label=f"bindings[{i}].install_id")
        as_str(binding["display_name"], label=f"bindings[{i}].display_name")

    resources = raw["resources"]
    require(isinstance(resources, list), "resources must be list")
    for i, item in enumerate(resources):
        resource = exact_fields(item, _RESOURCE, f"resources[{i}]")
        digest = as_str(resource["sha256"], label=f"resources[{i}].sha256")
        require(len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "resource sha256 must be lowercase hex")
        as_str(resource["role"], label=f"resources[{i}].role")
        license_name = as_str(resource["license"], label=f"resources[{i}].license")
        require(license_name in _LICENSES, "unsupported resource license")
        as_bool(resource["required"], label=f"resources[{i}].required")

    compat = exact_fields(raw["compat"], _COMPAT, "compat")
    as_str(compat["min_product_version"], label="compat.min_product_version")
    if compat["max_product_version"] is not None:
        as_str(compat["max_product_version"], label="compat.max_product_version")
    require(isinstance(compat["migrations"], list), "compat.migrations must be list")

    flags = exact_fields(raw["flags"], _FLAGS, "flags")
    as_bool(flags["includes_service_notes"], label="flags.includes_service_notes")
    as_bool(flags["customer_safe"], label="flags.customer_safe")
    require(flags["customer_safe"] is True, "customer_safe must be true for delivery backup")
    return raw


def schema_supported(manifest: dict) -> bool:
    schemas = manifest["schema_versions"]
    migrations = manifest["compat"]["migrations"]
    if schemas["grade_state"] > SUPPORTED_GRADE_STATE_SCHEMA or schemas["binding"] > SUPPORTED_BINDING_SCHEMA:
        return any(
            isinstance(item, dict)
            and item.get("from_grade_state") == schemas["grade_state"]
            and item.get("to_grade_state") == SUPPORTED_GRADE_STATE_SCHEMA
            for item in migrations
        ) and schemas["binding"] <= SUPPORTED_BINDING_SCHEMA
    return (
        schemas["grade_state"] == SUPPORTED_GRADE_STATE_SCHEMA
        and schemas["binding"] == SUPPORTED_BINDING_SCHEMA
    )
