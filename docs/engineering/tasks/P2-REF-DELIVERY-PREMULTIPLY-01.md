# P2-REF-DELIVERY-PREMULTIPLY-01 交付预乘策略

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **交付预乘** 约定（默认 straight；可选 premul）；policy `delivery-premultiply/v0.1`；只编排 `alpha-policy` 助手；**不**做显示 over；**不**关闭 P2 Gate；**不**触 F05。
- 范围与非目标：
  - 范围：`tools/delivery_premultiply.py`、`tools/verify_delivery_premultiply.py`、`tests/reference/delivery-premultiply-v0.1.json`、stage-trace、`checks.json`、`product/tests`、诚实文档追加。
  - 非目标：显示 over 合成；OBS 纹理交付实测；P2 Gate；`isolation_pass`；`contracts/`；F05。
- 产品Gate/授权依据：`docs/04` P2 项 2；负责人 standing gate throughput（不含 F05）。
- 风险：G0（编排胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`delivery-premultiply/v0.1` — `prepare_delivery_rgba_v01` / `restore_straight_rgba_v01` 只调 alpha-policy helpers；`limited_pack_carries_alpha=false`；`display_over=false`。
  - AC-02：固定 JSON 含 straight/premul/clip/zero-alpha；非法 mode 与负 alpha 拒绝。
  - AC-03：portable validator；`product/tests` 绿；docs/README 诚实；stage-trace 登记；无 `contracts/`。
  - AC-04：verifier 末行 `stage_status=synthetic_cpu_delivery_premultiply_not_display_over_not_obs_not_p2_gate`。
- 分支/Issue/PR：`codex/p2-ref-delivery-premultiply-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/68 · tip `81fdc09`
- 实施上下文：`cursor-author.p2-ref-delivery-premultiply-01`
- 作者测试：
  - `python -B tools/verify_delivery_premultiply.py` → 6/6，`invalid_delivery_rejections=2`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **305** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 23 stages，17 edges，17 paths
  - 证据：`docs/engineering/evidence/P2-REF-DELIVERY-PREMULTIPLY-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU 交付预乘约定；无显示 over；无 OBS；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-delivery-premultiply-01.r68`；reviewed tip `0ac72d6`；`P2-REF-DELIVERY-PREMULTIPLY-01-independent-review.md`；evidence `P2-REF-DELIVERY-PREMULTIPLY-01-review.json`；decision=pass，open_findings=0（作者四份 `author-*-run.txt` UTF-8 无 BOM；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-delivery-premultiply-01.q68`；tip `a3a481b`；`P2-REF-DELIVERY-PREMULTIPLY-01-qa.md`；evidence `P2-REF-DELIVERY-PREMULTIPLY-01-qa.json`；decision=pass，`open_findings=0`（四份 `qa-*-run.txt` UTF-8 无 BOM；QA 独立复跑 verifier / portable CI / unittest 305 / stage-trace 绿；AC-01–04 pass；`review.json` SHA256 未变）。
- 合并/发布授权：pending
