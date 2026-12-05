# P7-ISOL-F01-PATH 审查包

- 任务：`P7-ISOL-F01-PATH.md`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/41
- 分支：`codex/p7-isol-f01-grade-save-kill-path`
- 实施上下文：`cursor-author.p7-isol-f01-path`
- tip：以 PR head 为准（审查时 `931db39b5587785cab28fe8db90f278b88bcb79d`）
- 独立review：`cursor-review.p7-isol-f01-path.r41`（`P7-ISOL-F01-PATH-independent-review.md`，`P7-ISOL-F01-PATH-review.json` SHA256 `78c02f88831a72250b86f2af8f64f1b3203ff082899c9edbd9de96e0f29e0108`）

## 审查要点

1. AC-01..AC-05 是否由 case-machine 证据与代码共同满足。
2. runtime commit 是否真经 OBS 适配器（非仅 `UiWritePath` in-process）。
3. kill workbench 后读回是否证明最后提交；`isolation_pass` 必须仍 false；F02–F05 必须 not_run。
4. 不把 GPU capture_ok 失败伪装成 C02 全绿；诚实记录限制。
5. 无 `contracts/` 改动。
