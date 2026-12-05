# P2-REF-METHOD-B-SDR-CHAIN-01 QA

- 版本：QA 对象 tip `d828be1f5ea23454be0bf2bcc3ca0ab4fb1f7f95`（`d828be1`；含本 QA 提交；实现+review 基线 `c94492d`）；PR [#63](https://github.com/yxsj-tst/yx-color-workbench/pull/63) 分支 `codex/p2-ref-method-b-sdr-chain-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-method-b-sdr-chain-01`（与审查包一致）；review `cursor-review.p2-ref-method-b-sdr-chain-01.r63`；本 QA `cursor-qa.p2-ref-method-b-sdr-chain-01.q63`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-METHOD-B-SDR-CHAIN-01-review.json`（SHA256 `1353d82c4c8bc1bbd9a0d17db0741fc82c84185b8e5a23b272db1e79b59268de`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `method-b-sdr-chain/v0.1`；`run_method_b_sdr_chain_v01` 只读调 Method B `pipeline` 与 `pack_limited_rgb`；可选 `pack_limited_ycbcr` 为 **parallel_output**（非 RGB quant 之后串链） | 走读 `tools/method_b_sdr_chain.py` L34-67：`pipeline(hlg_rgb, profile)` → `pack_limited_rgb(sdr_signal)`；`include_parallel_ycbcr` 时同一 `sdr_signal` 调 `pack_limited_ycbcr`，`parallel_output.role=parallel_output_not_serial_after_rgb_quant`；`product/tests/test_method_b_sdr_chain.py` 经 unittest 覆盖 | pass |
| AC-02 | 固定 JSON 含 Method B anchor 6 锚点 HLG → `sdr_signal` + limited RGB 码（重算）+ 1 条非法 HLG 拒绝；传播 quant `clipped_flag` | `tests/reference/method-b-sdr-chain-v0.1.json` 6 向量 + `invalid_hlg_vectors` 负通道；QA `python -B tools/verify_method_b_sdr_chain.py` → 6/6、`invalid_hlg_rejections=1`、`parallel_ycbcr_vectors=6`、`max_abs_error=0`（`P2-REF-METHOD-B-SDR-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-03 | `checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；stage-trace 登记 `method_b_sdr_chain` 与 executable path；无 `contracts/` | `tools/ci/checks.json` 含 `verify_method_b_sdr_chain.py`；作者四份 `author-*-run.txt` 无 `FF FE`（UTF-8）；`python -m unittest discover -s product/tests -p test_*.py` → **281** OK（`P2-REF-METHOD-B-SDR-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-METHOD-B-SDR-CHAIN-01-qa-portable-ci-run.txt`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → 18 stages、17 edges、12 paths（`P2-REF-METHOD-B-SDR-CHAIN-01-qa-stage-trace-verify-run.txt`）；README/`docs/04` L37/`docs/05`/`docs/08` L88-91 不声称 P2 Gate/OBS 编码/平台交付；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_method_b_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；JSON `status` 同语义；`honesty.obs_encode` / `platform_delivery` 为 false | 走读 `method-b-sdr-chain-v0.1.json` `status` 与 `honesty`；QA verify 末行 `stage_status=synthetic_cpu_method_b_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；`stage-trace-v0.1.json` 含 `method_b_sdr_chain` 与 `method_b_sdr_chain_executable` | pass |

- 必跑命令：
  - `git pull` tip `d828be1f5ea23454be0bf2bcc3ca0ab4fb1f7f95`。
  - `python -B tools/verify_method_b_sdr_chain.py` → 6/6，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=6`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py` → **281** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 18 stages，17 edges，12 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS limited RGB/Y′CbCr 编码、平台交付、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；OBS/平台编码实测；GPU/设备链；固定链 JSON 无 `clipped_flag=true` 锚点（quant 子阶段已覆盖 clip 语义）。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-METHOD-B-SDR-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-METHOD-B-SDR-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU HLG→Method B anchor→limited RGB 编排链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、OBS/平台交付签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。