# P2-REF-SLOG3-NORMALIZE-01 S-Log3 → scene-linear 归一化 reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 S-Log3 归一化的合成 CPU 缺口；按 Sony Technical Summary 附录公开曲线定义 `slog3-normalize/v0.1`；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/slog3_normalize.py`、`tools/verify_slog3_normalize.py`、`tests/reference/slog3-normalize-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：S-Log2（仍开放）；P2 Gate；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2；`docs/05` 工作域矩阵；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`slog3-normalize/v0.1` — Sony 附录 decode（published）；normalized full-range code；`>1` clip+flag；负/非有限拒绝；线性超范围不 clamp。
  - AC-02：固定向量 JSON + verifier；含公开锚点（CV 95/420）、knee、串联 S-Gamut3/S-Gamut3.Cine→BT.2020（复用 `working-domain-vectors.json` 矩阵）。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：来源标注 published vs INFERENCE（clip 策略）；S-Log2 明示仍 open。
- 分支/Issue/PR：`codex/p2-ref-slog3-normalize-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/52 · tip `a181a62`
- 实施上下文：`cursor-author.p2-ref-slog3-normalize-01`
- 作者测试：
  - `python -B tools/verify_slog3_normalize.py` → 11/11 vectors，`working_domain_chained=3`，`published_anchor_checks=2`，`max_abs_error≈7.37e-15`
  - `python -m unittest discover -s product/tests -p test_*.py` → **200** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 CPU only；无 S-Log2；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-slog3-normalize-01.r52`；reviewed tip `bcf191d`；`P2-REF-SLOG3-NORMALIZE-01-independent-review.md`；evidence `P2-REF-SLOG3-NORMALIZE-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-slog3-normalize-01.q52`；tip `ce198bd`；`P2-REF-SLOG3-NORMALIZE-01-qa.md`；evidence `P2-REF-SLOG3-NORMALIZE-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-SLOG3-NORMALIZE-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：S-Log2；HDMI/legal 标签；相机→Magewell→OBS；P2 Gate 全项；`isolation_pass`；F05。