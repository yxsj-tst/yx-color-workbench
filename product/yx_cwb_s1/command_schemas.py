"""Product command schema names for S1 (wire shapes land in follow-up PRs)."""

REQUEST_SCHEMA = "yx-color-workbench.command-request.v0"
RESULT_SCHEMA = "yx-color-workbench.command-result.v0"

# Actions allowed once S2 lands; S1 only reserves the namespace.
RESERVED_GRADE_ACTIONS = (
    "set_grade_state",
    "restore_grade_state",
    "create_checkpoint",
    "query_status",
)
