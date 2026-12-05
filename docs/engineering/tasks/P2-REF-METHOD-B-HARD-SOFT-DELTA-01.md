# P2-REF-METHOD-B-HARD-SOFT-DELTA-01 HLG Method B hard/soft 数值差可执行比较

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：提供 hard vs soft Method B **可复现数值差**（同一 HLG → 只读 hard anchor + `gamut-soft-a5/v0`）；policy `method-b-hard-soft-delta/v0.1`；**不**发明 tone/gamut 公式；**不**关闭外观 Gate / P2 Gate、**不**声称 OBS/平台、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/method_b_hard_soft_delta.py`、`tools/verify_method_b_hard_soft_delta.py`、`tests/reference/method-b-hard-soft-delta-v0.1.json`、stage-trace、`checks.json`、`product/tests`、诚实文档追加。
  - 非目标：外观审定（P2 项 5）；P2 Gate 全项；`isolation_pass`；`contracts/`；F05；OBS/平台交付。
- 产品Gate/授权依据：`docs/04` P2 项 3/4 数值比较支撑；负责人 standing gate throughput（不含 F05）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`method-b-hard-soft-delta/v0.1` — `run_method_b_hard_soft_delta_v01` 只调 hard/soft pipelines（只读）+ 可选 `pack_limited_rgb`；`appearance_gate=false`。
  - AC-02：固定 JSON 含中性近零差 / soft 差异色 / 边界向量 + 非法 HLG 拒绝；可选并列 limited RGB 码差。
  - AC-03：portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_method_b_hard_soft_delta_not_appearance_gate_not_obs_not_p2_gate`。
- 分支/Issue/PR：`codex/p2-ref-method-b-hard-soft-delta-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/69 · tip 9ef9550
- 实施上下文：`cursor-author.p2-ref-method-b-hard-soft-delta-01`
- 作者测试：
  - `python -B tools/verify_method_b_hard_soft_delta.py` → 7/7，`invalid_hlg_rejections=1`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **308** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 24 stages，17 edges，18 paths
  - 证据：`docs/engineering/evidence/P2-REF-METHOD-B-HARD-SOFT-DELTA-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU hard/soft 数值差比较；无外观 Gate；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-method-b-hard-soft-delta-01.r69`；reviewed tip `4d43e5e`；`P2-REF-METHOD-B-HARD-SOFT-DELTA-01-independent-review.md`；evidence `P2-REF-METHOD-B-HARD-SOFT-DELTA-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8 无 BOM；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：`cursor-qa.p2-ref-method-b-hard-soft-delta-01.q69`；QA tip `40b89b4`；`P2-REF-METHOD-B-HARD-SOFT-DELTA-01-qa.md`；evidence `P2-REF-METHOD-B-HARD-SOFT-DELTA-01-qa.json` + `P2-REF-METHOD-B-HARD-SOFT-DELTA-01-qa-*-run.txt`（UTF-8 无 BOM）；decision=pass，open_findings=0（独立重跑 verifier 7/7、stage-trace、portable CI、unittest 308 OK；AC-01–04 pass；不声称 P2 Gate / 外观 Gate / OBS / F05）。
- 合并/发布授权：pending
