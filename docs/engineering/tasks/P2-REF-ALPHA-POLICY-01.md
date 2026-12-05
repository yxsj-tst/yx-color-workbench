# P2-REF-ALPHA-POLICY-01 Alpha 通道合成 CPU 策略

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **alpha** 的合成 CPU 缺口；定义 `alpha-policy/v0.1` 项目自有规则（RGB 颜色阶段正交直通、合法 alpha、straight 默认、premultiply/unpremultiply 辅助）；**不**发明显示合成；**不**关闭 P2 Gate、**不**声称硬件/OBS、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/alpha_policy.py`、`tools/verify_alpha_policy.py`、`tests/reference/alpha-policy-v0.1.json`、stage-trace 登记 `alpha_policy`、`tools/ci/checks.json`、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；OBS/预览 over 混合；预乘纹理交付；修改 Method B RGB 链；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「alpha」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值/元数据）；无 OBS/设备依赖。
- AC：
  - AC-01：`alpha-policy/v0.1` — `validate_alpha`（finite `[0,1]`、`<0`/非有限→`invalid_alpha`、`>1` clip+`clipped_flag`）；`apply_color_stage_passthrough_alpha`；`premultiply_rgb`；`unpremultiply_rgb`（`alpha==0`→rgb 0 + `zero_alpha`）；`describe_alpha_policy`。
  - AC-02：固定向量 JSON + verifier；straight 直通、clip `>1`、非法负值、premultiply 中灰×0.5、unpremultiply 往返、zero-alpha；非有限由单元测试覆盖。
  - AC-03：`checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON `synthetic_cpu_alpha_policy_not_display_compositing_not_hardware`；verifier 末行 `stage_status=synthetic_cpu_alpha_policy_passthrough_not_compositing_not_p2_gate_not_hardware`；stage-trace 登记 `alpha_policy` 与 `alpha_orthogonal` path。
- 分支/Issue/PR：`codex/p2-ref-alpha-policy-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/60 · tip `9245f61`
- 实施上下文：`cursor-author.p2-ref-alpha-policy-01`
- 作者测试：
  - `python -B tools/verify_alpha_policy.py` → 6/6 vectors，`clip_vectors=2`，`zero_alpha_vectors=1`，`invalid_alpha_rejections=1`，`max_abs_error=1.11e-16`
  - `python -m unittest discover -s product/tests -p test_*.py` → **258** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - `python -B tools/verify_stage_trace.py` → 14 stages，16 edges
  - 证据：`docs/engineering/evidence/P2-REF-ALPHA-POLICY-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU only；无 OBS 预乘交付/显示合成；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-alpha-policy-01.r60b`（re-review）；tip `9245f61`；`P2-REF-ALPHA-POLICY-01-independent-review.md`；evidence `P2-REF-ALPHA-POLICY-01-review.json`；decision=pass，open_findings=0（作者 portable-ci 证据 UTF-8；审查者 portable CI / unittest / verifier 绿；AC-01–04 pass）。前序 `r60` @ `b2f2916`：changes_requested（UTF-16 证据阻塞 AC-03）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-alpha-policy-01.q60`；tip `b9e18e0`；`P2-REF-ALPHA-POLICY-01-qa.md`；evidence `P2-REF-ALPHA-POLICY-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-ALPHA-POLICY-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：显示合成与交付预乘；OBS RGBA 预览链；P2 Gate 全项；`isolation_pass`；F05。