# P2-REF-BT709-OETF-01 BT.709 OETF / 逆 OETF CPU reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **Rec.709 / ITU709 transfer** 的合成 CPU 缺口；定义 `bt709-oetf/v0.1`（ITU-R BT.709-6 OETF + inverse）；诚实标注 **S-Cinetone 无公开逆 OETF**；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/bt709_oetf.py`、`tools/verify_bt709_oetf.py`、`tests/reference/bt709-oetf-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；BT.1886 显示 EOTF；limited Y′CbCr；S-Cinetone 逆曲线伪造；GPU；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2；`docs/05` 工作域矩阵；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：`bt709-oetf/v0.1` — ITU-R BT.709-6 公开分段 OETF/逆 OETF；`L≥0.018` 幂支；`>1` clip+`clipped_flag`（INFERENCE）；负/非有限拒绝；逆 OETF 后线性超范围不 clamp。
  - AC-02：固定向量 JSON + verifier；含黑/白/18% 灰、breakpoint ±1e-8、逆 OETF 向量集、往返、非法与 clip；串联 BT.709-D65→BT.2020（≥3）。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON 标注 published vs INFERENCE；`transfer.s_cinetone=camera_rendered_look_no_published_inverse_not_in_this_stage`；verifier 末行诚实 stage_status。
- 分支/Issue/PR：`codex/p2-ref-bt709-oetf-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/55 · tip `f02a945`
- 实施上下文：`cursor-author.p2-ref-bt709-oetf-01`
- 作者测试：
  - `python -B tools/verify_bt709_oetf.py` → 16/16 vectors，decode=10，encode=6，`working_domain_chained=3`，`encode_decode_round_trip=5`，`max_abs_error=0`
  - `python -m unittest discover -s product/tests -p test_*.py` → **219** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 CPU only；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：pass（tip `8676e92`；`cursor-review.p2-ref-bt709-oetf-01.r55`；`P2-REF-BT709-OETF-01-independent-review.md` + `P2-REF-BT709-OETF-01-review.json`；open findings=0）
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-bt709-oetf-01.q55`；`P2-REF-BT709-OETF-01-qa.md`；evidence `P2-REF-BT709-OETF-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-BT709-OETF-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：HDMI/legal 标签；相机→Magewell→OBS；S-Cinetone 真链；P2 Gate 全项；`isolation_pass`；F05。