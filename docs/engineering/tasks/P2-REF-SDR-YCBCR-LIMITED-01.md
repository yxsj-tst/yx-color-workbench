# P2-REF-SDR-YCBCR-LIMITED-01 SDR BT.709 limited Y′CbCr quant reference

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：在 Method B `sdr_signal` 与并列 `sdr-output-quant-limited/v0.1` 之后，定义并验证 **BT.709 studio/legal 8-bit Y′CbCr** 打包为独立合成 CPU reference；**不**关闭 P2 Gate、**不**声称 OBS 编码/平台交付、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/sdr_ycbcr_limited.py`、`tools/verify_sdr_ycbcr_limited.py`、`tests/reference/sdr-output-ycbcr-limited-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；OBS 编码器实测；平台推流 delivery；GPU；`isolation_pass=true`；`contracts/` 改动；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/08-method-b-anchor-profile-v0.1.md` Y′CbCr 输出节；`docs/04-evidence-and-open-questions.md` P2 量化/范围项；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯数值）；无 OBS/设备依赖。
- AC：
  - AC-01：BT.709 矩阵 → limited pack（Y 16–235，Cb/Cr 16–240）；超 `[0,1]` E′ 或舍入越界 **clip+`clipped_flag`**。
  - AC-02：unpack 逆矩阵 + 反量化；往返 pack 每分量码值误差 ≤1。
  - AC-03：固定向量 JSON + verifier；Method B anchor 6 点 `sdr_signal` 串联再验证。
  - AC-04：`tools/ci/checks.json` portable_validators 纳入 verifier；`product/tests` 绿；`docs/04`/`docs/08`/README 诚实边界；无 `contracts/` 改动；README **不**标 P2 Gate 通过。
- 分支/Issue/PR：`codex/p2-ref-sdr-ycbcr-limited-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/54 · tip `4060c63`
- 实施上下文：`cursor-author.p2-ref-sdr-ycbcr-limited-01`
- 作者测试：
  - `python -B tools/verify_sdr_ycbcr_limited.py` → 16/16 vectors，method_b_chained=6，luma_boundary=220，chroma_boundary=225，`round_trip_max_code_error_limit=1`
  - `python -m unittest discover -s product/tests -p test_*.py` → **212** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 限制：合成 CPU only；无 OBS 编码/平台 delivery 实测；无抖动/GPU；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-sdr-ycbcr-limited-01.r54`；reviewed tip `6d06234`；`P2-REF-SDR-YCBCR-LIMITED-01-independent-review.md`；evidence `P2-REF-SDR-YCBCR-LIMITED-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-sdr-ycbcr-limited-01.q54`；tip `a0ab2eb`；`P2-REF-SDR-YCBCR-LIMITED-01-qa.md`；evidence `P2-REF-SDR-YCBCR-LIMITED-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-SDR-YCBCR-LIMITED-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：P2 Gate 全项；OBS 编码实测；平台 delivery；抖动；GPU；HLG/采集真链；`isolation_pass`；F05。