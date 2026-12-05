# P7-ISOL-F02-PATH 审查包

- 任务：`P7-ISOL-F02-PATH.md`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/43
- 分支：`codex/p7-isol-f02-disconnect-write-gate`
- 实施上下文：`cursor-author.p7-isol-f02-path`
- tip：以 PR head 为准（审查 tip `117a8d0`）

## 审查要点

1. AC-01..AC-07 与案例机证据（`f02a1`）及代码一致。
2. `commit_grade_to_obs` 在门禁关闭时**不得**调用原生 submit；理由为 `disconnected` / `target_unconfirmed`。
3. A2 探针：F02 pass；F01 携带 pass；F03–F05 not_run；`isolation_pass=false`。
4. 无 `contracts/`；证据 UTF-8。
