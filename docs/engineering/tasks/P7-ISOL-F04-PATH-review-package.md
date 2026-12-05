# P7-ISOL-F04-PATH 审查包

- 任务：`P7-ISOL-F04-PATH.md`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/47
- 分支：`codex/p7-isol-f04-backup-restore`
- 实施上下文：`cursor-author.p7-isol-f04-path`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-07 与案例机证据（`f04a1`）及代码一致。
2. F04 为 A2 `backup_restore_b01_b06`（§2.1.4），**不是**预览/独立窗口语义。
3. 证据必填：`notes`、`backup_sha256`、`negative_codes`（非空 list）。
4. 探针：F04 pass；F01–F03 携带 pass；F05 `not_run`；`isolation_pass=false`；`customer_install_authorized=false`。
5. 无 `contracts/`；证据 UTF-8。