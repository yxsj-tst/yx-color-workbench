# P2-REF-OUT-OF-RANGE-02 QA

- 版本：QA 对象 tip `f10a3f67e366247d609224f2441096740ba21baa`（`f10a3f6`；含独立 review 提交）；实现 commit `c661a19030885356d8ba2826eb8139c14527f1b2`（`c661a19`）；PR [#71](https://github.com/yxsj-tst/yx-color-workbench/pull/71) 分支 `codex/p2-ref-out-of-range-02`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU out-of-range registry + probe 胶合（delivery-premultiply / display-over 扩展）；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-out-of-range-02`（与审查包一致）；review `cursor-review.p2-ref-out-of-range-02.r71`；本 QA `cursor-qa.p2-ref-out-of-range-02.q71`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现逻辑，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-OUT-OF-RANGE-02-review.json` 或 `P2-REF-OUT-OF-RANGE-02-independent-review.md`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `4a06a3a986a3beb6f70fd77c1c87a9c1a79c2a26289bd2e699da5403db7c3bb4`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `out-of-range/v0.1` 增补 `delivery_premultiply` 与 `display_over` stage 块（`behaviors` + `probes`）；新增 `reject_invalid_mode`；probe 只调既有 `prepare_delivery_rgba_v01` / `composite_over_v01` | 走读 `tools/out_of_range.py` `reject_invalid_mode` ∈ `VALID_BEHAVIORS`；`out-of-range-v0.1.json` 含 `delivery_premultiply` / `display_over` stage；`tools/verify_out_of_range.py` 派发 `delivery_premultiply.py` / `display_over.py` 仅；`product/tests/test_out_of_range.py` 随 QA unittest **313** OK（`P2-REF-OUT-OF-RANGE-02-qa-unittest-run.txt`） | pass |
| AC-02 | 固定 JSON 新增 **9** probe（delivery 4 + display 5）；总 **10** stage、**29** probe；mode/alpha/RGB 拒绝与 `>1` clip | JSON 计数 stages=10、probes=29；QA `python -B tools/verify_out_of_range.py` → 29/29、`reject_probes=13`、`clip_expect_probes=8`、`max_abs_error≈2.22e-15`（`P2-REF-OUT-OF-RANGE-02-qa-verify-run.txt`） | pass |
| AC-03 | `verify_out_of_range.py` 全绿；portable CI / `product/tests` 绿；docs/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_out_of_range.py`；QA portable CI → `ci_suite=portable: passed`，`OBS_runtime_device_delivery=not_run`（`P2-REF-OUT-OF-RANGE-02-qa-portable-ci-run.txt` UTF-8 无 BOM）；QA unittest **313** OK（`P2-REF-OUT-OF-RANGE-02-qa-unittest-run.txt`）；README / `docs/04` / `docs/05` 诚实（probe 边界、非全 stage 穷尽、非硬件、不关闭 P2 Gate）；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON `status` / `honesty` 保持非 Gate；verifier 末行 `stage_status=synthetic_cpu_out_of_range_registry_not_p2_gate_not_hardware` | 走读 `out-of-range-v0.1.json` `status=synthetic_cpu_out_of_range_registry_not_hardware_not_p2_gate`；`honesty.p2_gate` / `hardware_chain` / `isolation_pass` / `invents_color_math` 均为 false；QA verify 末行同 `stage_status`（`P2-REF-OUT-OF-RANGE-02-qa-verify-run.txt`）；QA `python -B tools/verify_stage_trace.py` → **25** stages、**17** edges、**19** paths（`P2-REF-OUT-OF-RANGE-02-qa-stage-trace-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `f10a3f67e366247d609224f2441096740ba21baa`。
  - `python -B tools/verify_out_of_range.py` → 10 stage / 29 probe 全绿。
  - `python -m unittest discover -s product/tests -p test_*.py`：**313** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：25 stages，17 edges，19 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** out-of-range verifier、stage-trace verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS 硬件链、外观 Gate、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；OBS/GPU 真链；全 25 stage OOR 穷尽；P2 Gate 全项；外观审定 PNG。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-OUT-OF-RANGE-02-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-OUT-OF-RANGE-02-qa-*-run.txt`（UTF-8，无 BOM）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU out-of-range registry（含 delivery-premultiply / display-over probe）在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链签收、外观 Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。