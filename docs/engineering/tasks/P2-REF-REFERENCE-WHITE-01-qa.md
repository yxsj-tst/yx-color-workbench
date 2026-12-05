# P2-REF-REFERENCE-WHITE-01 QA

- 版本：QA 对象 tip `90df7ca1637f99d32074a0e6304ccd06d6ca5e9a`（`90df7ca`；含独立 review 提交）；PR [#59](https://github.com/yxsj-tst/yx-color-workbench/pull/59) 分支 `codex/p2-ref-reference-white-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU 参考白亮度锚 metadata/数值；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-reference-white-01`（与审查包一致）；review `cursor-review.p2-ref-reference-white-01.r59`；本 QA `cursor-qa.p2-ref-reference-white-01.q59`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-REFERENCE-WHITE-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `30303daef137261f9c76dfe47a54a6cf6569abe3d3a9d36246f9d23638a75f4e`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `reference-white/v0.1` 命名锚 API：常量、`hlg_reference_white_rgb`、`sdr_diffuse_white_signal`、`scale_scene_relative_to_reference_white`（拒绝非有限与 `reference<=0`）；可选 `method_b_reference_white_sdr_signal` 只读 pipeline；`describe_anchors` | 走读 `tools/reference_white.py` L11 `POLICY_ID`、L13-14 HLG `0.75`/SDR `100 cd/m²`、L39-58 RGB/缩放拒绝；L61-77 只读 `hlg_display_eotf`/`pipeline`；L80-119 `describe_anchors` 与 `not_normative_itu_method_b`；`product/tests/test_reference_white.py` 随 256 OK unittest 覆盖常量、缩放拒绝、Method B 对齐与 display luma | pass |
| AC-02 | 固定向量 JSON + verifier：HLG 三元组、0.18 相对 1.0 缩放、Method B `0.75`→`sdr_signal`、SDR 漫射白 `1.0`、显示亮度锚；非法 reference 由 verifier + 单测 | 走读 `tests/reference/reference-white-v0.1.json` 5 向量 + `invalid_vectors`（`reference_linear=0`）；QA `python -B tools/verify_reference_white.py` → 5/5、`invalid_reference_white_rejections=1`、`max_abs_error=0`、`hlg_reference_white_display_luma_cd_m2=74.092293121243131`（`P2-REF-REFERENCE-WHITE-01-qa-verify-run.txt`） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_reference_white.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-REFERENCE-WHITE-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **256** OK（`P2-REF-REFERENCE-WHITE-01-qa-unittest-run.txt`）；README L142/`docs/04` L33/`docs/05` L45/`docs/08` 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS 硬件；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 诚实 `synthetic_cpu_reference_not_itu_normative_not_hardware`；γ=1.03 vs 文稿「约 78」记录；verifier 末行 `stage_status`；stage-trace 登记 `reference_white` 与 Method B path 边 | 走读 `reference-white-v0.1.json` L4 status、L5-10 `honesty`、`method_b_profile` γ note；`stage-trace-v0.1.json` `reference_white` 阶段与 `hlg_display_eotf`→`reference_white`→`method_b_anchor` 边；QA verify 末行 `stage_status=synthetic_cpu_reference_white_anchors_not_itu_unique_not_hardware_not_p2_gate`（`P2-REF-REFERENCE-WHITE-01-qa-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `90df7ca1637f99d32074a0e6304ccd06d6ca5e9a`。
  - `python -B tools/verify_reference_white.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**256** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；未单独重跑 `verify_stage_trace.py`（stage-trace 增量为 metadata 边登记，portable CI 仍含 stage-trace verifier）；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-REFERENCE-WHITE-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-REFERENCE-WHITE-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU 参考白锚在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。