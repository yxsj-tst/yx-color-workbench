# P2-REF-REC709-INPUT-CHAIN-01 QA

- 版本：QA 对象 tip `f5e7e52da5acd331a8ae0a8d80fa6b16ec4b2b7a`（`f5e7e52`；含独立 review `r62b` pass 提交）；PR [#62](https://github.com/yxsj-tst/yx-color-workbench/pull/62) 分支 `codex/p2-ref-rec709-input-chain-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-rec709-input-chain-01`（与审查包一致）；review `cursor-review.p2-ref-rec709-input-chain-01.r62b`；本 QA `cursor-qa.p2-ref-rec709-input-chain-01.q62`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-REC709-INPUT-CHAIN-01-review.json`（SHA256 `8b82773398f22b9cf4b0bc91bcf7d65a34c4a18a678faf16d718e3eb5ccf5e2f`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `rec709-input-chain/v0.1`；8/10-bit RGB + full/narrow；`run_rec709_input_chain_v01` 仅调 `expand_range_v01`、`decode_bt709_v01`、`load_to_working_matrix` 与既有 `apply_primary_matrix` | 走读 `tools/rec709_input_chain.py` L12 `POLICY_ID`、L42-74 `run_rec709_input_chain_v01` 编排与字段传播；`product/tests/test_rec709_input_chain.py` 覆盖 narrow 白场、clip/标志、未知 primary、verifier 重放；QA `python -B tools/verify_rec709_input_chain.py` → 5/5（`P2-REF-REC709-INPUT-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-02 | 固定 JSON：full 8 黑/白/18% 灰、narrow 8 码 16/235 黑/白 + 1 非法码；双精度中间量；传播 range 与 `clipped_flag` | `tests/reference/rec709-input-chain-v0.1.json` 5 向量 + 1 `invalid_vectors`（`256`→`invalid_code_value`）；QA verifier `passed=5`、`invalid_chain_input_rejections=1`、`max_abs_error=0`（同上日志） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；诚实文档；stage-trace 登记；无 `contracts/` | `tools/ci/checks.json` 含 `verify_rec709_input_chain.py`；作者四份 `author-*-run.txt` 无 `FF FE`（UTF-8）；`python -m unittest discover -s product/tests -p test_*.py` → **276** OK（`P2-REF-REC709-INPUT-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-REC709-INPUT-CHAIN-01-qa-portable-ci-run.txt`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → 17 stages、17 edges、11 paths（`P2-REF-REC709-INPUT-CHAIN-01-qa-stage-trace-verify-run.txt`）；README/`docs/04`/`docs/05` 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS/F05；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | JSON `status` 与 verifier 末行 `stage_status` 同为 `synthetic_cpu_rec709_input_chain_not_camera_hdmi_not_p2_gate` | 走读 `rec709-input-chain-v0.1.json` `status` 与 `honesty`；QA verify 末行 `stage_status=synthetic_cpu_rec709_input_chain_not_camera_hdmi_not_p2_gate`；`stage-trace-v0.1.json` 含 `rec709_input_chain` 与 `rec709_input_chain_executable` | pass |

- 必跑命令：
  - `git pull` tip `f5e7e52da5acd331a8ae0a8d80fa6b16ec4b2b7a`。
  - `python -B tools/verify_rec709_input_chain.py` → 5/5，`invalid_chain_input_rejections=1`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py` → **276** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 17 stages，17 edges，11 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称相机→Magewell→OBS、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；相机/OBS/HDMI 硬件；10-bit 固定向量（AC-02 所列锚点为 8-bit；10-bit 能力由既有 `range_expand` 承担）。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-REC709-INPUT-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-REC709-INPUT-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU Rec.709 SDR 输入链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。