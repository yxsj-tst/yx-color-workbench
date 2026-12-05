# P2-REF-METHOD-B-SOFT-SDR-CHAIN-01 QA

- 版本：QA 复跑基线 tip `ac14bf9b5989e0da4bf69017cd04705633628d80`（`ac14bf9`；含独立 review `r66` pass 记录）；PR [#66](https://github.com/yxsj-tst/yx-color-workbench/pull/66) 分支 `codex/p2-ref-method-b-soft-sdr-chain-01`；`origin/main...ac14bf9` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-method-b-soft-sdr-chain-01`（与审查包一致）；review `cursor-review.p2-ref-method-b-soft-sdr-chain-01.r66`；本 QA `cursor-qa.p2-ref-method-b-soft-sdr-chain-01.q66`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-review.json`（SHA256 `85488a721549d86562b027b86ada340689de34366a8b9ec016a25fa6d8f09656`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `method-b-soft-sdr-chain/v0.1`；`run_method_b_soft_sdr_chain_v01` 只读 soft `pipeline` + `pack_limited_rgb`；可选 `pack_limited_ycbcr` 为 **parallel_output**（非 RGB quant 之后串链） | 走读 `tools/method_b_soft_sdr_chain.py` L38-71：`_load_soft_pipeline()` → `pipeline(hlg_rgb, profile)` → `pack_limited_rgb(sdr_signal)`；`include_parallel_ycbcr` 时同一 `sdr_signal` 调 `pack_limited_ycbcr`，`parallel_output.role=parallel_output_not_serial_after_rgb_quant`；`product/tests/test_method_b_soft_sdr_chain.py` 经 unittest 覆盖 | pass |
| AC-02 | 固定 JSON 含中性/soft 差异/边界 HLG → `sdr_signal` + limited RGB 码（重算）+ 并列 Y′CbCr；1 条非法 HLG 拒绝 | `tests/reference/method-b-soft-sdr-chain-v0.1.json` 7 向量（黑/`neutral_50`/参考白/峰值/`yellow_soft`/`magenta_soft`/`red_boundary_clip`）+ `invalid_hlg_vectors` 负通道 → `invalid_hlg_signal`；QA `python -B tools/verify_method_b_soft_sdr_chain.py` → 7/7、`invalid_hlg_rejections=1`、`parallel_ycbcr_vectors=7`、`max_abs_error=0`（`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-03 | `checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；stage-trace 登记 `method_b_soft_sdr_chain` 与 executable path；无 `contracts/` | `tools/ci/checks.json` 含 `verify_method_b_soft_sdr_chain.py`；作者四份 `author-*-run.txt` 无 `FF FE`（UTF-8）；`python -m unittest discover -s product/tests -p test_*.py` → **297** OK（`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa-portable-ci-run.txt`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → 21 stages、17 edges、15 paths（`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa-stage-trace-verify-run.txt`）；README/`docs/04` L40/`docs/05` 不声称 P2 Gate/OBS 编码/平台交付/外观 Gate；`git diff origin/main...ac14bf9 -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_method_b_soft_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；JSON `status` 同语义；`honesty.obs_encode` / `platform_delivery` 为 false | 走读 `method-b-soft-sdr-chain-v0.1.json` `status` 与 `honesty`；QA verify 末行 `stage_status=synthetic_cpu_method_b_soft_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；`stage-trace-v0.1.json` 含 `method_b_soft_sdr_chain` 与 `method_b_soft_sdr_chain_executable` | pass |

- 必跑命令：
  - `git pull` 复跑基线 tip `ac14bf9b5989e0da4bf69017cd04705633628d80`。
  - `python -B tools/verify_method_b_soft_sdr_chain.py` → 7/7，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=7`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py` → **297** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 21 stages，17 edges，15 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称 OBS limited RGB/Y′CbCr 编码、平台交付、外观审定 Gate、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；OBS/平台编码实测；GPU/设备链。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU HLG→gamut-soft-a5→limited RGB soft 链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、OBS/平台交付签收、外观 Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。