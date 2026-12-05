# P2-REF-METHOD-B-SOFT-SDR-CHAIN-01 HLG Method B soft → limited RGB 可执行 CPU 链

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 3/4 中 **一条** soft 输出链（HLG → `gamut-soft-a5/v0` → limited RGB）；policy `method-b-soft-sdr-chain/v0.1`；**不**发明 tone/gamut 公式；**不**关闭 P2 Gate / 外观 Gate、**不**声称 OBS/平台、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/method_b_soft_sdr_chain.py`、`tools/verify_method_b_soft_sdr_chain.py`、`tests/reference/method-b-soft-sdr-chain-v0.1.json`、stage-trace、`checks.json`、`product/tests`、诚实文档追加。
  - 非目标：外观审定；P2 Gate 全项；`isolation_pass`；`contracts/`；F05。
- 产品Gate/授权依据：`docs/04` P2 项 3/4；负责人 standing gate throughput（不含 F05）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`method-b-soft-sdr-chain/v0.1` — `run_method_b_soft_sdr_chain_v01` 只调 soft pipeline + `pack_limited_rgb`；可选并列 `pack_limited_ycbcr`。
  - AC-02：固定 JSON 含中性/soft 差异/边界向量 + 非法 HLG 拒绝；并列 Y′CbCr。
  - AC-03：portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_method_b_soft_sdr_chain_not_obs_encode_not_platform_not_p2_gate`。
- 分支/Issue/PR：`codex/p2-ref-method-b-soft-sdr-chain-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/66 · tip `52fea3a`
- 实施上下文：`cursor-author.p2-ref-method-b-soft-sdr-chain-01`
- 作者测试：
  - `python -B tools/verify_method_b_soft_sdr_chain.py` → 7/7，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=7`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **297** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 21 stages，17 edges，15 paths
  - 证据：`docs/engineering/evidence/P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU soft 输出链；无外观 Gate；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-method-b-soft-sdr-chain-01.r66`；reviewed tip `73774b6`；`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-independent-review.md`；evidence `P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-method-b-soft-sdr-chain-01.q66`；tip 见含本 QA 提交之分支 HEAD；`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa.md`；evidence `P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-METHOD-B-SOFT-SDR-CHAIN-01-review.json` 未改。
- 合并/发布授权：pending
