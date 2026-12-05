# P2-REF-COLOR-SUPERWHITE-01 彩色 HLG super-white 策略 v0

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：为高饱和彩色 `HLG>1` 在 Method B tone map 后仍带色度、而审定套件此前将彩色输入限制在 `[0,1]` 的缺口，定义并验证项目自有 `color-superwhite/v0` CPU reference；**不**关闭 P2 Gate、**不**关闭外观 Gate、**不**声称 HLG 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/color_superwhite.py`、`tools/verify_color_superwhite.py`、`tests/reference/color-superwhite-v0.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：扩展审定 PNG 输入域；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04`、`docs/10` 已记录缺口；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`color-superwhite/v0` — 中性等亮 `HLG>1` 峰值→白；彩色 `HLG>1` mapped-Y 中性轴去饱和或收成白；`HLG∈[0,1]` 与 `gamut-hard/v0` 一致。
  - AC-02：记录 `policy` / `chroma_reduced`；拒绝非有限/负 HLG。
  - AC-03：固定向量 JSON + verifier（中性 SW、饱和红/蓝 SW、范围内彩色、黑、峰值）。
  - AC-04：`checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/08`/`docs/10`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
- 分支/Issue/PR：`codex/p2-ref-color-superwhite-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/51 · tip `4d30337`
- 实施上下文：`cursor-author.p2-ref-color-superwhite-01`
- 作者测试：
  - `python -B tools/verify_color_superwhite.py` → 6/6 vectors，colored_superwhite=2，invalid_hlg=1，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **194** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 CPU only；审定 PNG 输入域未扩展；无 GPU/OBS HLG 真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-color-superwhite-01.r51`；reviewed tip `4d54265`；`P2-REF-COLOR-SUPERWHITE-01-independent-review.md`；evidence `P2-REF-COLOR-SUPERWHITE-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-color-superwhite-01.q51`；tip `483870a`；`P2-REF-COLOR-SUPERWHITE-01-qa.md`；evidence `P2-REF-COLOR-SUPERWHITE-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-COLOR-SUPERWHITE-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：外观审定仍 `[0,1]` 彩色输入；GPU；真机 HLG；P2 Gate 全项；`isolation_pass`；F05。