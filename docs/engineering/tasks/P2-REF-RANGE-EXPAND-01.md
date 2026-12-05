# P2-REF-RANGE-EXPAND-01 RGB integer code range expand CPU reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **范围转换**（输入侧 RGB 整数码展开）的合成 CPU 缺口；定义 `range-expand/v0.1`（8/10-bit RGB full 与 narrow/partial/legal）；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/range_expand.py`、`tools/verify_range_expand.py`、`tests/reference/range-expand-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；Y′CbCr decode 路径（别处已有）；`sdr-output-quant` / Y′CbCr 交付打包；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「范围转换」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`range-expand/v0.1` — 8/10-bit RGB；`full` 与 `narrow`（`partial`/`legal` 别名）；narrow 公式与 below/above 标志；展开前不 clamp；拒绝 bool/非整数/越界/未知 range 或 bit_depth。
  - AC-02：固定向量 JSON + verifier；含 8-bit full 黑/白、8-bit narrow 16/235/255、10-bit narrow 64/940/1023（1023≈1.0947488584474885）、below-black 标志、partial 别名；非法向量由 verifier + 单元测试覆盖。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON 标注 RGB-only、非 delivery pack；下游顺序仅文档说明；verifier 末行诚实 `stage_status`（含 `not_delivery_pack`）；**S-Cinetone** 仍无逆曲线、本阶段不伪造。
- 分支/Issue/PR：`codex/p2-ref-range-expand-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/56 · tip `62a7bb5`
- 实施上下文：`cursor-author.p2-ref-range-expand-01`
- 作者测试：
  - `python -B tools/verify_range_expand.py` → 7/7 vectors，`invalid_range_expand_rejections=3`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **230** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 证据：`docs/engineering/evidence/P2-REF-RANGE-EXPAND-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU only；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-range-expand-01.r56`；reviewed tip `97a8b12`；`P2-REF-RANGE-EXPAND-01-independent-review.md`；evidence `P2-REF-RANGE-EXPAND-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-range-expand-01.q56`；tip `bccafd4`；`P2-REF-RANGE-EXPAND-01-qa.md`；evidence `P2-REF-RANGE-EXPAND-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-RANGE-EXPAND-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：HDMI/legal 标签；相机→Magewell→OBS；P2 Gate 全项；`isolation_pass`；F05。