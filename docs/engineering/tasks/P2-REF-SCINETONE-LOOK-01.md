# P2-REF-SCINETONE-LOOK-01 S-Cinetone camera-rendered look CPU reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **Rec.709/S-Cinetone 输入路径** 的合成 CPU 缺口；定义 `scinetone-look/v0.1` 为 **相机渲染 look** 安全输入路径（range-expand 后 identity + clip）；诚实标注 **无公开逆 OETF**、工作域串联 **not_applicable**；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/scinetone_look.py`、`tools/verify_scinetone_look.py`、`tests/reference/scinetone-look-v0.1.json`、portable CI、`product/tests`、诚实文档追加、`bt709-oetf-v0.1.json` 中 `s_cinetone` 指针。
  - 非目标：P2 Gate；scene-linear / Log / HLG 解码；BT.709 逆 OETF 冒充 S-Cinetone；工作域矩阵串联；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「Rec.709/S-Cinetone 输入路径」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`scinetone-look/v0.1` — 输入归一化 look RGB；finite/非负校验 → `invalid_scinetone_signal`；`>1` clip+`clipped_flag`（INFERENCE）；输出 identity `look_rgb`；`scene_linear_decode=false`。
  - AC-02：固定向量 JSON + verifier；黑/中灰/白、`>1` clip、非法负值；`transfer=CAMERA_RENDERED_LOOK`；`working_domain_chain=not_applicable_no_published_inverse`。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON 声明 Sony help 页描述 look、**无 published inverse**；未来实测须新 policy；verifier 末行诚实 `stage_status`；`bt709-oetf` JSON `s_cinetone` 指向本阶段。
- 分支/Issue/PR：`codex/p2-ref-scinetone-look-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/57 · tip `2947167`
- 实施上下文：`cursor-author.p2-ref-scinetone-look-01`
- 作者测试：
  - `python -B tools/verify_scinetone_look.py` → 4/4 vectors，`clip_vectors=1`，`invalid_scinetone_rejections=1`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **236** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 证据：`docs/engineering/evidence/P2-REF-SCINETONE-LOOK-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU only；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-scinetone-look-01.r57`；reviewed tip `9b4d3df`；`P2-REF-SCINETONE-LOOK-01-independent-review.md`；evidence `P2-REF-SCINETONE-LOOK-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-scinetone-look-01.q57`；tip `cf939a0`；`P2-REF-SCINETONE-LOOK-01-qa.md`；evidence `P2-REF-SCINETONE-LOOK-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-SCINETONE-LOOK-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：HDMI/legal 标签；相机→Magewell→OBS；S-Cinetone 实测逆曲线；P2 Gate 全项；`isolation_pass`；F05。