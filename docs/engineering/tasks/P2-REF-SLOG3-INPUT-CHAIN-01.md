# P2-REF-SLOG3-INPUT-CHAIN-01 S-Log3 → 工作域可执行 CPU 输入链

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 3 中 **一条** 可执行合成 CPU Log 输入链（归一化 S-Log3 浮点 → `slog3-normalize` → S-Gamut3/S-Gamut3.Cine `to_working_matrix`）；policy `slog3-input-chain/v0.1`；**不**发明 transfer 公式；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/slog3_input_chain.py`、`tools/verify_slog3_input_chain.py`、`tests/reference/slog3-input-chain-v0.1.json`、stage-trace 登记、`tools/ci/checks.json`、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate 全项；range-expand 整数码入链；HLG/输出量化链；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 3；负责人 standing gate throughput 授权（不含 F05）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`slog3-input-chain/v0.1` — 归一化 S-Log3 浮点；`run_slog3_input_chain_v01` 只调 `normalize_slog3_v01` 与 `load_to_working_matrix`/`apply_primary_matrix`；默认 `S-Gamut3-D65`，可选 `S-Gamut3.Cine-D65`。
  - AC-02：固定 JSON 含 published 黑/18% 灰/白、clip>1、混合码、S-Gamut3.Cine 灰；非法负值拒绝；中间量与 `working_rgb` 双精度录入；传播 `clipped_flag`。
  - AC-03：`checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；stage-trace 登记 `slog3_input_chain` 与 executable path；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_slog3_input_chain_not_camera_hdmi_not_p2_gate`；JSON `status` 同语义。
- 分支/Issue/PR：`codex/p2-ref-slog3-input-chain-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/64 · tip `46f5bed`
- 实施上下文：`cursor-author.p2-ref-slog3-input-chain-01`
- 作者测试：
  - `python -B tools/verify_slog3_input_chain.py` → 6/6 vectors，`invalid_chain_input_rejections=1`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **287** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - `python -B tools/verify_stage_trace.py` → 19 stages，17 edges，13 paths
  - 证据：`docs/engineering/evidence/P2-REF-SLOG3-INPUT-CHAIN-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU 单条 S-Log3 输入链；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-slog3-input-chain-01.r64`；tip `4fe2af4`；`P2-REF-SLOG3-INPUT-CHAIN-01-independent-review.md`；evidence `P2-REF-SLOG3-INPUT-CHAIN-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-slog3-input-chain-01.q64`；tip `f825a7f`；`P2-REF-SLOG3-INPUT-CHAIN-01-qa.md`；evidence `P2-REF-SLOG3-INPUT-CHAIN-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-SLOG3-INPUT-CHAIN-01-review.json` 未改。
- 合并/发布授权：pending
