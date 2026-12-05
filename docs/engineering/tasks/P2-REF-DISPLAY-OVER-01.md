# P2-REF-DISPLAY-OVER-01 显示 over 合成（Porter-Duff src-over）

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **显示 over** 合成约定；policy `display-over/v0.1`；Porter-Duff / CSS-compatible src-over；alpha 校验/premul 只调 `alpha-policy`；**不**关闭 P2 Gate / 外观 Gate；**不**触 F05；**不**声称 OBS 纹理合成。
- 范围与非目标：
  - 范围：`tools/display_over.py`、`tools/verify_display_over.py`、`tests/reference/display-over-v0.1.json`、stage-trace、`checks.json`、`product/tests`、诚实文档追加。
  - 非目标：OBS/GPU 纹理合成实测；外观 Gate；P2 Gate 全项；`isolation_pass`；`contracts/`；F05。
- 产品Gate/授权依据：`docs/04` P2 项 2；负责人 standing gate throughput（不含 F05）。
- 风险：G0（合成公式 + alpha-policy 胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`display-over/v0.1` — `composite_over_v01` 用 alpha-policy validate/premul/unpremul；Porter-Duff src-over；`appearance_gate=false`；`obs_texture_compositing=false`。
  - AC-02：固定 JSON 含 opaque/半透明/零 alpha/premul/clip 向量 + 非法 mode/负 alpha/短 RGB 拒绝。
  - AC-03：portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_display_over_not_obs_texture_not_appearance_gate_not_p2_gate`。
- 分支/Issue/PR：`codex/p2-ref-display-over-01` · PR pending
- 实施上下文：`cursor-author.p2-ref-display-over-01`
- 作者测试：
  - `python -B tools/verify_display_over.py` → 6/6，`invalid_display_over_rejections=3`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **312** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 25 stages，17 edges，19 paths
  - 证据：`docs/engineering/evidence/P2-REF-DISPLAY-OVER-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU 显示 over；无 OBS 纹理；无外观 Gate；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-display-over-01.r70`；reviewed tip `0403716`；`P2-REF-DISPLAY-OVER-01-independent-review.md`；evidence `P2-REF-DISPLAY-OVER-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8 无 BOM；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-display-over-01.q70`；tip `18af03f`；`P2-REF-DISPLAY-OVER-01-qa.md`；evidence `P2-REF-DISPLAY-OVER-01-qa.json`；decision=pass，`open_findings=0`（四份 `qa-*-run.txt` UTF-8 无 BOM；QA 独立复跑 verifier / portable CI / unittest 312 / stage-trace 绿；AC-01–04 pass；`review.json` SHA256 未变）。
- 合并/发布授权：pending
