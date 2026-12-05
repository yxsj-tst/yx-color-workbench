# P2-REF-SDR-YCBCR-LIMITED-01 QA

- 版本：QA 对象 tip `a0ab2eba270ca53506ab0ead487598b150333c3d`（`a0ab2eb`；含独立 review 与 CI retrigger）；PR [#54](https://github.com/yxsj-tst/yx-color-workbench/pull/54) 分支 `codex/p2-ref-sdr-ycbcr-limited-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-sdr-ycbcr-limited-01`（与审查包一致）；review `cursor-review.p2-ref-sdr-ycbcr-limited-01.r54`；本 QA `cursor-qa.p2-ref-sdr-ycbcr-limited-01.q54`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-SDR-YCBCR-LIMITED-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `d9decffc6d0f8f5c0613db66b6b008a084a92d47b0ff6b1aed5829227a0fcd96`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | BT.709 矩阵 → limited pack（Y 16–235，Cb/Cr 16–240）；超 `[0,1]` E′ 或量化越界 **clip+`clipped_flag`** | 走读 `tools/sdr_ycbcr_limited.py` L42-88 与 `tests/reference/sdr-output-ycbcr-limited-v0.1.json` `pack`/`project_owned`；独立 `python -B tools/verify_sdr_ycbcr_limited.py` → 16/16（`P2-REF-SDR-YCBCR-LIMITED-01-qa-verify-run.txt`） | pass |
| AC-02 | unpack 逆矩阵 + 反量化；往返 pack 每分量码值误差 ≤1 | `unpack_limited_ycbcr` / `round_trip_max_code_error` 走读 L91-104；verifier `luma_boundary_codes_checked=220`、`chroma_boundary_codes_checked=225`、`round_trip_max_code_error_limit=1`（同上日志） | pass |
| AC-03 | 固定向量 JSON + Method B anchor 6 点 `sdr_signal` 串联验证 | JSON 16 向量（6× `method-b-anchor-profile-v0.1`）；verifier `method_b_chained_vectors=6`；`product/tests/test_sdr_ycbcr_limited.py` 经 unittest 套件覆盖 | pass |
| AC-04 | portable CI 含 verifier；`product/tests` 绿；`docs/04`/`docs/08`/README 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_sdr_ycbcr_limited.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SDR-YCBCR-LIMITED-01-qa-portable-ci-run.txt`，UTF-8）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **212** OK（`P2-REF-SDR-YCBCR-LIMITED-01-qa-unittest-run.txt`）；README/`docs/04` L25/`docs/08` L95-106 与 verifier `stage_status` 不声称 P2 Gate/`isolation_pass`/OBS 编码/平台 delivery；`git diff origin/main...HEAD -- contracts/` 空 | pass |

- 必跑命令：
  - `git pull` tip `a0ab2eba270ca53506ab0ead487598b150333c3d`。
  - `python -B tools/verify_sdr_ycbcr_limited.py`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：212 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI 与 `product/tests`；并对 AC-01..02 做实现与边界公式走读（不另造宽松阈值）。未声称 OBS limited Y′CbCr 输出、`isolation_pass`、P2 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；真实 OBS 编码/平台 delivery；抖动；GPU；HLG/采集真链；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SDR-YCBCR-LIMITED-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；运行日志见本页 `P2-REF-SDR-YCBCR-LIMITED-01-qa-*-run.txt`。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU BT.709 limited 8-bit Y′CbCr reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、OBS limited Y′CbCr 链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。