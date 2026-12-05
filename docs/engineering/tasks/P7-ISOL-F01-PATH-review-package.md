# P7-ISOL-F01-PATH 审查包

- 任务：`P7-ISOL-F01-PATH.md`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/41
- 分支：`codex/p7-isol-f01-grade-save-kill-path`
- 实施上下文：`cursor-author.p7-isol-f01-path`
- tip：以 PR head 为准（当前约 `3ae477a`）

## 审查要点

1. AC-01..AC-05 是否由 case-machine 证据与代码共同满足。
2. runtime commit 是否真经 OBS 适配器（非仅 `UiWritePath` in-process）。
3. kill workbench 后读回是否证明最后提交；`isolation_pass` 必须仍 false；F02–F05 必须 not_run。
4. 不把 GPU capture_ok 失败伪装成 C02 全绿；诚实记录限制。
5. 无 `contracts/` 改动。
