# P2-REF-RANGE-EXPAND-01 QA

- 版本：QA 对象 tip `bccafd4b3573b65ec351895f4dd4b16bdf5c2188`（`bccafd4`；含独立 review 提交）；PR [#56](https://github.com/yxsj-tst/yx-color-workbench/pull/56) 分支 `codex/p2-ref-range-expand-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-range-expand-01`（与审查包一致）；review `cursor-review.p2-ref-range-expand-01.r56`；本 QA `cursor-qa.p2-ref-range-expand-01.q56`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-RANGE-EXPAND-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `691af97354cf825703d60501ed26b74e5bf5b7408c421e637191ced7fdbb29e6`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 8/10-bit RGB；`full` 与 `narrow`（`partial`/`legal` 别名）；narrow 公式与 below/above 标志；展开前不 clamp；拒绝 bool/非整数/越界/未知 range 或 bit_depth | 走读 `tools/range_expand.py` L9-16 8/10-bit 与 `partial`/`legal`→`narrow`、L45-51 narrow 公式、L65-69 不 clamp 仅标志、L32-36 bool/非整数/越界拒绝、L27-28 未知 bit_depth；QA `python -B tools/verify_range_expand.py` → 7/7、`invalid_range_expand_rejections=3`（`P2-REF-RANGE-EXPAND-01-qa-verify-run.txt`） | pass |
| AC-02 | 固定向量 JSON + verifier；8-bit full 黑/白、8-bit narrow 16/235/255、10-bit narrow 64/940/1023（1023≈1.0947488584474885）、below-black、partial 别名；非法向量覆盖 | `tests/reference/range-expand-v0.1.json` 7 向量 + 3 `invalid_vectors`（含 10-bit 1023 与 `partial` 别名）；QA verifier `count=7 passed=7`、`max_abs_error=0`（同上日志） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_range_expand.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-RANGE-EXPAND-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -m unittest discover -s product/tests -p test_*.py` → **230** OK（`P2-REF-RANGE-EXPAND-01-qa-unittest-run.txt`）；README/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/相机 HDMI；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON 标注 RGB-only、非 delivery pack；下游顺序仅文档；verifier 末行诚实 `stage_status`（含 `not_delivery_pack`）；S-Cinetone 无逆曲线伪造 | 走读 `range-expand-v0.1.json` `not_ycbcr_decode`/`not_delivery_pack`/`downstream_note`；QA verify 末行 `stage_status=synthetic_cpu_reference_range_expand_not_camera_hdmi_not_p2_gate_not_delivery_pack`（`P2-REF-RANGE-EXPAND-01-qa-verify-run.txt`） | pass |

- 必跑命令：
  - `git pull` tip `bccafd4b3573b65ec351895f4dd4b16bdf5c2188`。
  - `python -B tools/verify_range_expand.py`。
  - `python -m unittest discover -s product/tests -p test_*.py`：**230** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；S-Cinetone 真链；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-RANGE-EXPAND-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-RANGE-EXPAND-01-qa-*-run.txt`（UTF-8）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU RGB range-expand reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。