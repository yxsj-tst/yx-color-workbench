# P2-REF-OUT-OF-RANGE-01 QA

- 版本：QA 对象 tip `8d7a92ebe2036d9173e8a7d382222c6524575888`（`8d7a92e`；含独立 review 提交）；PR [#61](https://github.com/yxsj-tst/yx-color-workbench/pull/61) 分支 `codex/p2-ref-out-of-range-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU out-of-range registry + probe 胶合；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-out-of-range-01`（与审查包一致）；review `cursor-review.p2-ref-out-of-range-01.r61`；本 QA `cursor-qa.p2-ref-out-of-range-01.q61`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-OUT-OF-RANGE-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `5afe56af2a8e67147d393f1fd446285b7de015ec65614c197d5884dbc8375ef0`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `out-of-range/v0.1` — `load_out_of_range_registry` / `validate_registry` / `describe_out_of_range_registry`；每 stage `behaviors` + 非空 `probes`；行为枚举与 spec 一致 | 走读 `tools/out_of_range.py` L13 `POLICY_ID`、L15-24 六种 `VALID_BEHAVIORS`、L26-44 stage/probe 校验；`product/tests/test_out_of_range.py` 随 QA unittest **271** OK（`P2-REF-OUT-OF-RANGE-01-qa-unittest-run.txt`） | pass |
| AC-02 | 固定 JSON 登记 8 个已有 stage、20 probe（reject / clip+flag / preserve / passthrough alpha）；verifier 只调既有 API | `tests/reference/out-of-range-v0.1.json` **8** stage、**20** probe；走读 `tools/verify_out_of_range.py` `run_probe` 派发既有 stage 模块；QA `python -B tools/verify_out_of_range.py` → 20/20、`reject_probes=7`、`clip_expect_probes=8`、`max_abs_error=2.22e-15`（`P2-REF-OUT-OF-RANGE-01-qa-verify-run.txt`） | pass |
| AC-03 | `checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_out_of_range.py`；QA portable CI pass（`P2-REF-OUT-OF-RANGE-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；unittest **271** OK（`P2-REF-OUT-OF-RANGE-01-qa-unittest-run.txt`）；README/`docs/04`/`docs/05`/`docs/08` 不声称 P2 Gate/`isolation_pass`/硬件/OBS/F05；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON `synthetic_cpu_out_of_range_registry_not_hardware_not_p2_gate`；verifier 末行诚实 `stage_status`；stage-trace 登记 `out_of_range` 与 `out_of_range_registry` path | 走读 `out-of-range-v0.1.json` status 与 `honesty` 四项 false；QA verify 末行 `stage_status=synthetic_cpu_out_of_range_registry_not_p2_gate_not_hardware`；`stage-trace-v0.1.json` 含 `out_of_range` 阶段与 `out_of_range_registry` path、**无** `out_of_range` 在 `edges`；QA `python -B tools/verify_stage_trace.py` → **16** stages、**17** edges、**10** paths（`P2-REF-OUT-OF-RANGE-01-qa-stage-trace-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `8d7a92ebe2036d9173e8a7d382222c6524575888`。
  - `python -B tools/verify_out_of_range.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**271** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：**16** stages，**17** edges，**10** paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** out-of-range verifier、stage-trace verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；全链 CPU double reference 仍 open；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-OUT-OF-RANGE-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-OUT-OF-RANGE-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU out-of-range 注册表在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。