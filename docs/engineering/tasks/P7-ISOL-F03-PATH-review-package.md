# P7-ISOL-F03-PATH 审查包

- 任务：`P7-ISOL-F03-PATH.md`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/45
- 分支：`codex/p7-isol-f03-preview-lifecycle`
- 实施上下文：`cursor-author.p7-isol-f03-path`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-07 与 `f03a1` 证据及代码一致。
2. 四相：no_frame / heartbeat_timeout / reconnect 新 token+grade 不变 / close unbound+无原生写。
3. 探针：F03 pass；F01+F02 携带 pass；F04/F05 not_run；`isolation_pass=false`。
4. 无 `contracts/`；证据 UTF-8。
