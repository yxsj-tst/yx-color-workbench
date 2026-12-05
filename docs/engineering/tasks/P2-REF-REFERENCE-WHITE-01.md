# P2-REF-REFERENCE-WHITE-01 参考白亮度锚 CPU reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **参考白** 的合成 CPU 缺口；定义 `reference-white/v0.1` 项目自有命名亮度锚（HLG `0.75` 信号参考白、anchor profile 下 HDR 显示 cd/m²、SDR `100 cd/m²` 漫射白与 Method B 链上 `sdr_signal` 只读重算）；**不**发明缺失 ITU Method B 参数为规范值；**不**关闭 P2 Gate、**不**声称硬件/OBS、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/reference_white.py`、`tools/verify_reference_white.py`、`tests/reference/reference-white-v0.1.json`、stage-trace 登记、`tools/ci/checks.json`、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；修改 `yx-method-b-anchor-profile-v0.1` 常数；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「参考白」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值/元数据）；无 OBS/设备依赖。
- AC：
  - AC-01：`reference-white/v0.1` — `POLICY_ID`、`describe_anchors()`、HLG/SDR 命名常量、`hlg_reference_white_rgb()`、`sdr_diffuse_white_signal()`、`scale_scene_relative_to_reference_white`（拒绝非有限与 `reference<=0`）；可选 `method_b_reference_white_sdr_signal(profile)` 只读 pipeline。
  - AC-02：固定向量 JSON + verifier；HLG 三元组、0.18 相对 1.0 缩放、Method B HLG `0.75`→`sdr_signal` 精确重算、SDR 漫射白 `1.0`、显示亮度锚；非法 reference 由 verifier + 单元测试（非有限另测）覆盖。
  - AC-03：`checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON `synthetic_cpu_reference_not_itu_normative_not_hardware`；verifier 末行 `stage_status=synthetic_cpu_reference_white_anchors_not_itu_unique_not_hardware_not_p2_gate`；stage-trace 登记 `reference_white` 与 Method B path 边。
- 分支/Issue/PR：`codex/p2-ref-reference-white-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/59 · tip `b4d58ac`
- 实施上下文：`cursor-author.p2-ref-reference-white-01`
- 作者测试：
  - `python -B tools/verify_reference_white.py` → 5/5 vectors，`invalid_reference_white_rejections=1`，`max_abs_error=0`，`hlg_reference_white_display_luma_cd_m2=74.092293121243131`（`γ=1.03`）
  - `python -m unittest discover -s product/tests -p test_*.py` → **256** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - `python -B tools/verify_stage_trace.py` → 14 stages，17 edges
  - 证据：`docs/engineering/evidence/P2-REF-REFERENCE-WHITE-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU only；无 HDMI/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-reference-white-01.r59`；reviewed tip `f738f8f`；`P2-REF-REFERENCE-WHITE-01-independent-review.md`；evidence `P2-REF-REFERENCE-WHITE-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-reference-white-01.q59`；tip `90df7ca`；`P2-REF-REFERENCE-WHITE-01-qa.md`；evidence `P2-REF-REFERENCE-WHITE-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-REFERENCE-WHITE-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：相机→Magewell→OBS；P2 Gate 全项；`isolation_pass`；F05。