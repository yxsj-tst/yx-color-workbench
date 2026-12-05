# P2-REF-STAGE-TRACE-01 QA

- 版本：QA 对象 tip `680efada73cf28b5c2040e2f5144e249ba656a55`（`680efad`；含独立 review 提交）；PR [#58](https://github.com/yxsj-tst/yx-color-workbench/pull/58) 分支 `codex/p2-ref-stage-trace-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU stage-trace metadata；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-stage-trace-01`（与审查包一致）；review `cursor-review.p2-ref-stage-trace-01.r58`；本 QA `cursor-qa.p2-ref-stage-trace-01.q58`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-STAGE-TRACE-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `e276214ab6018b9a6b9be3699ccd0cd26137e796278517138695f2ab99107cb3`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `stage-trace/v0.1` 唯一 stage id；每阶段含 `id`/`policy`/`role`/`in_domain`/`out_domain`/`status`；role/status 枚举校验 | 走读 `tools/stage_trace.py` L9 `POLICY_ID`、L11-31 `VALID_ROLES`/`VALID_STATUSES`、L33-35 `REQUIRED_STAGE_KEYS`、L49-69 duplicate/非法 role/status/空字段；fixture 13 唯一 id；`product/tests/test_stage_trace.py` 随 249 OK unittest 覆盖 duplicate、invalid role/status、missing field | pass |
| AC-02 | 登记仓库已有 policy 只读引用；声明边仅连已有 stage；禁止边由 verifier + 单测覆盖 | 走读 `tests/reference/stage-trace-v0.1.json` 只读 refs 与 16 声明边；QA `python -B tools/verify_stage_trace.py` → `stages=13`、`edges=16`、`forbidden_edges=4`、`legal_edge_samples=3`、`illegal_edge_rejections=4`（`P2-REF-STAGE-TRACE-01-qa-verify-run.txt`）；单测覆盖 legal、scinetone→working forbidden、quant∥ycbcr serial forbidden、undeclared | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_stage_trace.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-STAGE-TRACE-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **249** OK（`P2-REF-STAGE-TRACE-01-qa-unittest-run.txt`）；README L142/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS 硬件；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 诚实 `parallel_outputs`（quant-limited ∥ ycbcr-limited）；`forbidden_edges` 含 scinetone→working-domain；verifier 末行诚实 `stage_status` | 走读 `stage-trace-v0.1.json` `parallel_outputs`、`forbidden_edges`（含 `scinetone_look`→`working_domain_primary`）、`honesty.p2_gate=false`；QA verify 末行 `stage_status=synthetic_cpu_stage_trace_registry_not_p2_gate_not_hardware`（`P2-REF-STAGE-TRACE-01-qa-verify-run.txt`）；`edge_check_samples.illegal` 含 scinetone→working 样本 | pass |

- 必跑命令：
  - `git pull` tip `680efada73cf28b5c2040e2f5144e249ba656a55`。
  - `python -B tools/verify_stage_trace.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**249** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；各数值 verifier 自动串联执行；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-STAGE-TRACE-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-STAGE-TRACE-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU stage-trace 注册表在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。