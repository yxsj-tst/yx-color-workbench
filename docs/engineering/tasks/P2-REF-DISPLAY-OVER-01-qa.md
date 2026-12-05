# P2-REF-DISPLAY-OVER-01 QA

- 版本：QA 对象 tip `18af03f487c3683cadf3a876ede8e78e52759121`（`18af03f`；含独立 review 提交）；实现 commit `04037161623215b844ee33ebeaebbabba0026dd6d`（`0403716`）；PR [#70](https://github.com/yxsj-tst/yx-color-workbench/pull/70) 分支 `codex/p2-ref-display-over-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU 显示 over（Porter-Duff src-over）参考；无 OBS 纹理 / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-display-over-01`（与审查包一致）；review `cursor-review.p2-ref-display-over-01.r70`；本 QA `cursor-qa.p2-ref-display-over-01.q70`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现逻辑，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-DISPLAY-OVER-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `9e54701d092d5be7bdf4b61cb17fe06b90c9e8de8bd4bb2cc2b9e2155ac600c6`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `display-over/v0.1`：`composite_over_v01` 经 alpha-policy `validate_alpha` / `premultiply_rgb` / `unpremultiply_rgb`；Porter-Duff src-over；`appearance_gate=false`；`obs_texture_compositing=false` | 走读 `tools/display_over.py` L20 `POLICY_ID`、L35-86 `composite_over_v01`（straight/premul 分支、L84-85 诚实标志）、L89-99 `describe_display_over`（`p2_gate=False`）；`product/tests/test_display_over.py` 随 **312** OK unittest | pass |
| AC-02 | 固定 JSON：opaque/half/zero src alpha/透明 dst/premul/clip 向量 + 非法 mode/负 alpha/短 RGB 拒绝 | 走读 `tests/reference/display-over-v0.1.json` 6 向量 + 3 条 `invalid_vectors`；QA `python -B tools/verify_display_over.py` → 6/6、`invalid_display_over_rejections=3`、`max_abs_error=0`（`P2-REF-DISPLAY-OVER-01-qa-verify-run.txt`） | pass |
| AC-03 | portable validator 入 CI；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/` | `tools/ci/checks.json` 含 `verify_display_over.py`；QA `python -B tools/ci/run_checks.py --suite portable` → `ci_suite=portable: passed`（`OBS_runtime_device_delivery=not_run`；`P2-REF-DISPLAY-OVER-01-qa-portable-ci-run.txt` UTF-8 无 BOM）；QA `python -m unittest discover -s product/tests -p test_*.py` → **312** OK（`P2-REF-DISPLAY-OVER-01-qa-unittest-run.txt`）；README / `docs/04` / `docs/05` 诚实（非 OBS 纹理、非外观 Gate、不关闭 P2 Gate）；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_display_over_not_obs_texture_not_appearance_gate_not_p2_gate`；stage-trace 登记 `display_over` 与 `display_over_executable` path | 走读 `display-over-v0.1.json` L3-11 `status`/`honesty`；QA verify 末行同 `stage_status`（`P2-REF-DISPLAY-OVER-01-qa-verify-run.txt`）；QA `python -B tools/verify_stage_trace.py` → **25** stages、**17** edges、**19** paths（`P2-REF-DISPLAY-OVER-01-qa-stage-trace-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `18af03f487c3683cadf3a876ede8e78e52759121`。
  - `python -B tools/verify_display_over.py` → 6/6，`invalid_display_over_rejections=3`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**312** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：25 stages，17 edges，19 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、stage-trace verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS 纹理合成、外观 Gate、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；OBS/GPU 纹理合成实测；P2 Gate 全项；外观审定 PNG。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-DISPLAY-OVER-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-DISPLAY-OVER-01-qa-*-run.txt`（UTF-8，无 BOM）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU 显示 over 策略在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、OBS 纹理签收、外观 Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。