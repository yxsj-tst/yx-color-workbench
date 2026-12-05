# P7-ISOL-F01-PATH review

- 对象：PR [#41](https://github.com/yxsj-tst/yx-color-workbench/pull/41)，分支 `codex/p7-isol-f01-grade-save-kill-path`，tip `931db39b5587785cab28fe8db90f278b88bcb79d`（`origin/main` 对比 `931db39..`）。diff 12 文件：运行时写入路径、F01 探针/脚本、证据 JSON、任务卡；**无 `contracts/`** 改动。
- 实施上下文：`cursor-author.p7-isol-f01-path`；本审查 `cursor-review.p7-isol-f01-path.r41`；`independence=independent`。
- 检查范围：AC-01..AC-05 符合性；`RuntimeWritePath` 相对 `UiWritePath` 的运行时 pipe 提交；kill 后 pipe/场景读回；`isolation_pass` 与 F02–F05；诚实记录 `native_capture_ok`/write_gate；声明类 claims。

## AC 核对

| AC | 结论 | 证据 |
|----|------|------|
| AC-01 | pass | `tools/run_p7_isol_f01_grade_save_kill.py` L35–51、L106–107：仅允许 `review/runtime-private` 下 portable `obs64`，已有非测试实例则 `refusing` |
| AC-02 | pass | `product/yx_cwb_ui/runtime_path.py`：`c02_native_command_client.Client` + 二次 `write_permit`；F01 脚本 L56–76 使用 `RuntimeWritePath`+`WorkbenchUiBridge` 调 CDL/一级后 `submit_grade_state_hash`；`summary.json` / probe 含 `obs_version`、`binding_id`、`grade_state_sha256`、commit `outcome=accepted` |
| AC-03 | pass | 脚本 L308–329 杀占位工作台进程后 L346–371 仍 pipe query + 场景文件读回；`readback.pipe_ok`/`scene_ok`/`matches_commit=true`，`workbench_killed=true`；`obs_exit_code=0` |
| AC-04 | pass | `f01a5/summary.json` 与 `P7-ISOL-F01-authorized-probe.json`：`f01_result=pass`，`isolation_pass=false`，F02–F05 `not_run`；`export_p7_isol_f01_result.py` L76–79 拒绝 `isolation_pass=true` |
| AC-05 | pass | `git diff origin/main...HEAD -- contracts/` 空；本机 `python -m unittest discover -s product/tests -p test_*.py` → 178 OK；`bridge.py` claims：`obs_connected_runtime` 仅 `RuntimeWritePath` 且 `connected` 时为 true，`obs_grade_commit_wired` 独立为 true（布线声明） |

## 发现

无 blocking 发现。已核对的非阻断说明：

1. **诚实性 / GPU**：commit 映射为 `awaiting_save_confirmation`、`write_gate=blocked`、`native_capture_ok=false`（`summary.json` L7–31），与任务卡作者限制一致；F01 判定仍要求 pipe+场景读回（脚本 L371–372），未用 mapped result 掩盖读回失败。
2. **release_sha 相对 HEAD**：probe 钉 `release_sha=b618c253`（F01 跑通时的产品 tip）；HEAD `931db39` 仅更新 probe 钉扎，无 `product/` 增量。可接受；`931db39` 提交说明写 “current tip” 易误解（实际钉的是父提交）。
3. **工作台 kill 模型**：F01 在驱动进程内执行 `WorkbenchUiBridge`+`RuntimeWritePath`，`workbench_killed` 指杀 sleep 占位进程，非完整 Qt 工作台二进制；运行时 OBS pipe 提交仍经原生适配器，读回在 kill 后完成。真机 UI 进程边界未在本刀验证。

## 本审查执行

- 已读：`docs/engineering/review.md`、任务卡、审查包、`origin/main...931db39` diff、证据 summary + authorized-probe。
- 已跑：产品单测 178 OK（本机）。
- 未跑：案例机 `run_p7_isol_f01_grade_save_kill.py` 全流、portable/windows CI job、OBS 33、F02–F05（无本机隔离 OBS 与作者同环境授权）。

## 结论

**reviewed，decision=pass**（`open_findings=0`）。不授权合并、不代替 QA、不构成 `isolation_pass`。