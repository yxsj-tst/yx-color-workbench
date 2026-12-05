# P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01 彩色 HLG super-white → limited RGB 可执行 CPU 链

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 3/4 中 **一条** colored-superwhite 输出链（HLG → `color-superwhite/v0` → limited RGB）；policy `color-superwhite-sdr-chain/v0.1`；**不**发明 tone/gamut 公式；**不**关闭 P2 Gate / 外观 Gate、**不**声称 OBS/平台、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/color_superwhite_sdr_chain.py`、`tools/verify_color_superwhite_sdr_chain.py`、`tests/reference/color-superwhite-sdr-chain-v0.1.json`、stage-trace、`checks.json`、`product/tests`、诚实文档追加。
  - 非目标：外观审定；P2 Gate 全项；`isolation_pass`；`contracts/`；F05。
- 产品Gate/授权依据：`docs/04` P2 项 3/4；负责人 standing gate throughput（不含 F05）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`color-superwhite-sdr-chain/v0.1` — `run_color_superwhite_sdr_chain_v01` 只调 `pipeline_color_superwhite_v0` + `pack_limited_rgb`；可选并列 `pack_limited_ycbcr`；传播 `policy_path`/`chroma_reduced`。
  - AC-02：固定 JSON 含 color-superwhite/v0 六向量 + 非法 HLG 拒绝；并列 Y′CbCr。
  - AC-03：portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_color_superwhite_sdr_chain_not_obs_encode_not_platform_not_p2_gate`。
- 分支/Issue/PR：`codex/p2-ref-color-superwhite-sdr-chain-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/67 · tip `5a104e4`
- 实施上下文：`cursor-author.p2-ref-color-superwhite-sdr-chain-01`
- 作者测试：
  - `python -B tools/verify_color_superwhite_sdr_chain.py` → 6/6，`invalid_hlg_rejections=1`，`parallel_ycbcr_vectors=6`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **301** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 22 stages，17 edges，16 paths
  - 证据：`docs/engineering/evidence/P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU colored-superwhite 输出链；无外观 Gate；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-color-superwhite-sdr-chain-01.r67`；reviewed tip `c73c751`；`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-independent-review.md`；evidence `P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8 无 BOM；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：`cursor-qa.p2-ref-color-superwhite-sdr-chain-01.q67`；QA tip `90b33b5`；`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa.md`；evidence `P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01-qa.json`；decision=pass，`open_findings=0`（四份 `qa-*-run.txt` UTF-8 无 BOM；QA 独立复跑 verifier / portable CI / unittest 301 / stage-trace 绿；AC-01–04 pass；`review.json` SHA256 未变）。
- 合并/发布授权：pending
