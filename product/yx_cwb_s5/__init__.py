"""P7 S5: delivery backup (.yxcb) build, verify, restore gate."""

from .manifest import FORMAT, FORMAT_VERSION, validate_manifest
from .package import BindingSpec, BuiltBackup, ResourceBlob, build_delivery_backup, sha256_hex
from .protocol import ProtocolError
from .restore import DeviceBinding, RestorePoint, RestoreSession
from .verify import VerifyResult, verify_delivery_backup

__all__ = [
    "FORMAT",
    "FORMAT_VERSION",
    "ProtocolError",
    "validate_manifest",
    "BindingSpec",
    "ResourceBlob",
    "BuiltBackup",
    "build_delivery_backup",
    "sha256_hex",
    "VerifyResult",
    "verify_delivery_backup",
    "DeviceBinding",
    "RestorePoint",
    "RestoreSession",
]
