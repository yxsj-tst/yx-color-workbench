# P2-REF-SDR-QUANT-LIMITED-01 QA

- 版本：QA 对象 tip `6eed5e277179a5a65cc8a9cb0d2ad6bb955efbf3`（`6eed5e2`；含独立 review 提交）；PR [#50](https://github.com/yxsj-tst/yx-color-workbench/pull/50) 分支 `codex/p2-ref-sdr-quant-limited-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-sdr-quant-limited-01`（与审查包一致）；review `cursor-review.p2-ref-sdr-quant-limited-01.r50`；本 QA `cursor-qa.p2-ref-sdr-quant-limited-01.q50`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-SDR-QUANT-LIMITED-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `d579aa81d3e4288396f235dacc142d1e203a7b3839f48eeb8148b5f1e6945062`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | pack `round(16+signal×219)` 夹 `[16,235]`；超范围或 NaN **clip+`clipped_flag`** | 走读 `tools/sdr_output_quant_limited.py` L10-31 与 `tests/reference/sdr-output-quant-limited-v0.1.json` clip 向量；独立 `python -B tools/verify_sdr_output_quant_limited.py` → 14/14（`P2-REF-SDR-QUANT-LIMITED-01-qa-verify-run.txt`） | pass |
| AC-02 | unpack `(code-16)/219`；往返 pack 每通道码值误差 ≤1 | `round_trip_code_error` / `verify_boundary_samples` 走读；verifier `boundary_codes_checked=220`、`round_trip_max_code_error_limit=1`（同上日志） | pass |
| AC-03 | 固定向量 JSON + Method B anchor 6 点 `sdr_signal` 串联验证 | JSON 14 向量（6× `method-b-anchor-profile-v0.1`）；verifier `method_b_chained_vectors=6`；`product/tests/test_sdr_output_quant_limited.py` 经 unittest 套件覆盖 | pass |
| AC-04 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/08`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_sdr_output_quant_limited.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SDR-QUANT-LIMITED-01-qa-portable-ci-run.txt`，UTF-8）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **190** OK（`P2-REF-SDR-QUANT-LIMITED-01-qa-unittest-run.txt`）；README/`docs/04` L24/`docs/08` 不声称 P2 Gate/`isolation_pass`/平台编码；`git diff origin/main...HEAD -- contracts/` 空 | pass |

- 必跑命令：
  - `git pull` tip `6eed5e277179a5a65cc8a9cb0d2ad6bb955efbf3`。
  - `python -B tools/verify_sdr_output_quant_limited.py`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：190 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01..02 做实现与边界公式走读（不另造宽松阈值）。未声称 OBS limited 输出、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；真实 OBS limited 输出；Y′CbCr；抖动；GPU；HLG/采集真链；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SDR-QUANT-LIMITED-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；运行日志见本页 `P2-REF-SDR-QUANT-LIMITED-01-qa-*-run.txt`。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU 8-bit limited RGB reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、OBS limited 链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。