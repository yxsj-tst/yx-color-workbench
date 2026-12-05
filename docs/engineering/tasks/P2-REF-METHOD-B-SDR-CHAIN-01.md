# P2-REF-METHOD-B-SDR-CHAIN-01 HLG Method B → limited RGB 可执行 CPU 链

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 3/4 中 **一条** 可执行合成 CPU 输出链（HLG 浮点 RGB → 只读 Method B anchor `sdr_signal` → `sdr-output-quant-limited/v0.1`）；policy `method-b-sdr-chain/v0.1`；**不**修改 Method B profile 常量、**不**发明 tone curve；**不**关闭 P2 Gate、**不**声称 OBS 编码/平台交付、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/method_b_sdr_chain.py`、`tools/verify_method_b_sdr_chain.py`、`tests/reference/method-b-sdr-chain-v0.1.json`、stage-trace 登记、`tools/ci/checks.json`、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate 全项；GPU/OBS 编码实测；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 3/4；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`method-b-sdr-chain/v0.1` — `run_method_b_sdr_chain_v01` 只读调 Method B `pipeline` 与 `pack_limited_rgb`；可选 `pack_limited_ycbcr` 为 **parallel_output**（非 RGB quant 之后串链）。
  - AC-02：固定 JSON 含 Method B anchor 6 锚点 HLG → `sdr_signal` + limited RGB 码（重算）+ 1 条非法 HLG 拒绝；传播 quant `clipped_flag`。
  - AC-03：`checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；stage-trace 登记 `method_b_sdr_chain` 与 executable path；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_method_b_sdr_chain_not_obs_encode_not_platform_not_p2_gate`；JSON `status` 同语义；`honesty.obs_encode` / `platform_delivery` 为 false。
- 分支/Issue/PR：`codex/p2-ref-method-b-sdr-chain-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/63 · tip `bee84f4`
- 实施上下文：`cursor-author.p2-ref-method-b-sdr-chain-01`
- 作者测试：
  - `python -B tools/verify_method_b_sdr_chain.py` → 6/6 vectors，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=6`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **281** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - `python -B tools/verify_stage_trace.py` → 18 stages，17 edges，12 paths
  - 证据：`docs/engineering/evidence/P2-REF-METHOD-B-SDR-CHAIN-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU 单条 HLG→limited RGB 链；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-method-b-sdr-chain-01.r63`；reviewed tip `98fc4f9`；`P2-REF-METHOD-B-SDR-CHAIN-01-independent-review.md`；evidence `P2-REF-METHOD-B-SDR-CHAIN-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-method-b-sdr-chain-01.q63`；tip `d828be1`；`P2-REF-METHOD-B-SDR-CHAIN-01-qa.md`；evidence `P2-REF-METHOD-B-SDR-CHAIN-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-METHOD-B-SDR-CHAIN-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：其余输入/输出 CPU 链仍 open；OBS/平台编码；P2 Gate 全项；`isolation_pass`；F05。