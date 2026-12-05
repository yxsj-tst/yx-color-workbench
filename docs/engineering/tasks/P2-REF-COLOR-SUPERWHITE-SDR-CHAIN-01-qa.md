# P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01 QA

- 版本：QA 对象 tip `90b33b5c63c2450414a9ffcdab753c3400e2e291`（`90b33b5`；含独立 review 提交 `c73c751`）；PR [#67](https://github.com/yxsj-tst/yx-color-workbench/pull/67) 分支 `codex/p2-ref-color-superwhite-sdr-chain-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU colored-superwhite 输出链 reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-color-superwhite-sdr-chain-01`（与审查包一致）；review `cursor-review.p2-ref-color-superwhite-sdr-chain-01.r67`；本 QA `cursor-qa.p2-ref-color-superwhite-sdr-chain-01.q67`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现逻辑，未 merge，未 attest，未改 `P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-review.json`。审查证据仍为 `decision=pass`、`open_findings=0`（SHA256 `49154dd576b1f4d60308f62cbd265b320af8ea3a62333f2a68a5b203f942508c`，与本 QA 开始前一致）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `color-superwhite-sdr-chain/v0.1` 编排：只调 `pipeline_color_superwhite_v0` + `pack_limited_rgb`；可选并列 `pack_limited_ycbcr`；传播 `policy_path`/`chroma_reduced` | 走读 `tools/color_superwhite_sdr_chain.py` L27-61（`run_color_superwhite_sdr_chain_v01`）；无内联 tone/gamut 公式 | pass |
| AC-02 | 固定 JSON：color-superwhite/v0 六向量 + 非法 HLG 拒绝；六向量均含并列 Y′CbCr | `tests/reference/color-superwhite-sdr-chain-v0.1.json` 6 向量 + `invalid_hlg_vectors`（`negative_channel`）；独立 `python -B tools/verify_color_superwhite_sdr_chain.py` → 6/6、`parallel_ycbcr_vectors=6`、`invalid_hlg_rejections=1`（`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-03 | portable validator 入 CI；`product/tests` 绿；stage-trace 登记；README/`docs/04`/`docs/05` 诚实；无 `contracts/` | `tools/ci/checks.json` 含 `verify_color_superwhite_sdr_chain.py`；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa-portable-ci-run.txt`，UTF-8，`OBS_runtime_device_delivery=not_run`）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **301** OK（`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/verify_stage_trace.py` → stages=22、edges=17、paths=16（`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa-stage-trace-verify-run.txt`）；`git diff origin/main...HEAD -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_color_superwhite_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；JSON `status`/honesty 不声称 P2 Gate 等 | 走读 `verify_color_superwhite_sdr_chain.py` L110-112 与向量 JSON `status`/`honesty`；QA verifier 末行与 `max_abs_error=0`（同上 verify 日志） | pass |

- 必跑命令：
  - `git pull` tip `90b33b5c63c2450414a9ffcdab753c3400e2e291`。
  - `python -B tools/verify_color_superwhite_sdr_chain.py` → 6/6，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=6`，`max_abs_error=0`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：301 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py`：stages=22，edges=17，paths=16。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/04 做实现与 JSON 走读。未声称 OBS/GPU、`isolation_pass`、P2 Gate、外观 Gate 或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；真实 HLG 采集链；GPU；P2 Gate 全项；外观审定 PNG。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa.json` 仅含 `merge_policy.py` 规定的 assessment 键集合（无附加元数据）；运行日志见本页 `P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa-*-run.txt`（UTF-8，无 BOM）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU `color-superwhite-sdr-chain/v0.1` 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、外观 Gate、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。