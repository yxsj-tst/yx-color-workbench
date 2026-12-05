# P2-REF-SLOG2-NORMALIZE-01 QA

- 版本：QA 对象 tip `a06ff51dafce414081337788dd7ab81634273f22`（`a06ff51`；含独立 review 提交）；PR [#53](https://github.com/yxsj-tst/yx-color-workbench/pull/53) 分支 `codex/p2-ref-slog2-normalize-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-slog2-normalize-01`（与审查包一致）；review `cursor-review.p2-ref-slog2-normalize-01.r53`；本 QA `cursor-qa.p2-ref-slog2-normalize-01.q53`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-SLOG2-NORMALIZE-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `f2f26a7ef4bc8ee0094d463b1873eac2d149e6ec98d0f14e714aa1e1cf5b02de`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | Sony Technical Paper IRE 公式与 published 常数；normalized full-range code；`>1` clip+`clipped_flag`；负/非有限拒绝；线性超范围不 clamp | 走读 `tools/slog2_normalize.py` L10-22 published IRE 常数、L26-28 CV→IRE、L44-53 clip+flag、L56-67 分段 decode、`validate_slog2_rgb` 非法拒绝、解码不对线性 reflection clamp；`tests/reference/slog2-normalize-v0.1.json` 超范围/clip 向量；独立 `python -B tools/verify_slog2_normalize.py` → 11/11（`P2-REF-SLOG2-NORMALIZE-01-qa-verify-run.txt`，UTF-8） | pass |
| AC-02 | 固定向量 JSON + verifier；Sony 表格锚点 CV 347/582、knee、3 条 S-Gamut3 / S-Gamut3.Cine→BT.2020 串联 | JSON 锚点与 `working_chain`；verifier `working_domain_chained=3`、`published_anchor_checks=4`、`encode_round_trip_vectors=7`、`invalid_slog2_rejections=1`、`max_abs_error=2.2204460492503131e-15`（同上日志） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_slog2_normalize.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SLOG2-NORMALIZE-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **207** OK（`P2-REF-SLOG2-NORMALIZE-01-qa-unittest-run.txt`）；README L20/`docs/04` L27/`docs/05` L43-45 不声称 P2 Gate/`isolation_pass`/相机 HDMI；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | published vs INFERENCE 来源标注；与 S-Log3 并列、不重复声称真链 | 走读 `slog2-normalize-v0.1.json` `transfer.source` / `out_of_range_code` 与 `transfer.slog3=separate_policy_slog3-normalize_v0.1`；`docs/05` 与 verifier `stage_status=synthetic_cpu_reference_sony_published_curve_not_camera_hdmi_not_p2_gate`（verify 日志） | pass |

- 必跑命令：
  - `git pull` tip `a06ff51dafce414081337788dd7ab81634273f22`。
  - `python -B tools/verify_slog2_normalize.py`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：207 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01/AC-04 做实现与 JSON 走读（不另造宽松阈值）。未声称 Sony→Magewell→OBS、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；HDMI/legal 标签；相机/OBS 真链；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SLOG2-NORMALIZE-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；运行日志见本页 `P2-REF-SLOG2-NORMALIZE-01-qa-*-run.txt`。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU S-Log2→scene-linear reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、Sony 硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。