# P2-REF-SLOG2-NORMALIZE-01 S-Log2 → scene-linear 归一化 reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 S-Log2 归一化的合成 CPU 缺口；按 Sony S-Log2 Technical Paper V1.0 公开 IRE 曲线定义 `slog2-normalize/v0.1`（与已合入 `slog3-normalize/v0.1` 并列）；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/slog2_normalize.py`、`tools/verify_slog2_normalize.py`、`tests/reference/slog2-normalize-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装；HDMI/legal 标签真机。
- 产品Gate/授权依据：`docs/04` P2 项 2；`docs/05` 工作域矩阵；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`slog2-normalize/v0.1` — Sony Technical Paper IRE 公式与 published 常数；normalized full-range code；`>1` clip+flag；负/非有限拒绝；线性超范围不 clamp。
  - AC-02：固定向量 JSON + verifier；含 Sony 表格锚点（CV 347/582 等）、knee、串联 S-Gamut3/S-Gamut3.Cine→BT.2020（只读 `working-domain-vectors.json` 矩阵）。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：来源标注 published vs INFERENCE（clip 策略）；与 S-Log3 并列、不重复声称真链。
- 分支/Issue/PR：`codex/p2-ref-slog2-normalize-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/53 · tip `63abc4b`
- 实施上下文：`cursor-author.p2-ref-slog2-normalize-01`
- 作者测试：
  - `python -B tools/verify_slog2_normalize.py` → 11/11 vectors，`working_domain_chained=3`，`published_anchor_checks=4`，`max_abs_error≈2.22e-15`
  - `python -m unittest discover -s product/tests -p test_*.py` → **207** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 CPU only；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-slog2-normalize-01.r53`；reviewed tip `ced89a9`；`P2-REF-SLOG2-NORMALIZE-01-independent-review.md`；evidence `P2-REF-SLOG2-NORMALIZE-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-slog2-normalize-01.q53`；tip `a06ff51`；`P2-REF-SLOG2-NORMALIZE-01-qa.md`；evidence `P2-REF-SLOG2-NORMALIZE-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-SLOG2-NORMALIZE-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：HDMI/legal 标签；相机→Magewell→OBS；P2 Gate 全项；`isolation_pass`；F05。