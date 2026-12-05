# P2-REF-STAGE-TRACE-01 Synthetic CPU stage trace registry

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **stage trace** 的合成 CPU metadata 缺口；定义 `stage-trace/v0.1` 注册表（有序阶段、policy id、域、诚实 applicability 与禁止边）；**不**关闭 P2 Gate、**不**声称相机/HDMI/OBS 硬件、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/stage_trace.py`、`tools/verify_stage_trace.py`、`tests/reference/stage-trace-v0.1.json`、portable CI、`product/tests`、诚实文档追加。
  - 非目标：新颜色数学；P2 Gate；GPU；端到端自动串联执行；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「stage trace」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（纯 metadata/校验）；无 OBS/设备依赖。
- AC：
  - AC-01：`stage-trace/v0.1` — 唯一 stage id；每阶段含 `id`/`policy`/`role`/`in_domain`/`out_domain`/`status`；role/status 枚举校验。
  - AC-02：登记仓库已有 policy 只读引用（range-expand、bt709-oetf、S-Log2/3、working-domain 矩阵、HLG display EOTF、Method B anchor、gamut-soft-a5、color-superwhite、并列 SDR quant/ycbcr、scinetone look）；声明边仅连已有 stage；禁止边样本由 verifier + 单测覆盖。
  - AC-03：`tools/ci/checks.json` portable_validators；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实边界；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON 诚实 `parallel_outputs`（quant-limited ∥ ycbcr-limited）；`forbidden_edges` 含 scinetone→working-domain；verifier 末行 `stage_status=synthetic_cpu_stage_trace_registry_not_p2_gate_not_hardware`。
- 分支/Issue/PR：`codex/p2-ref-stage-trace-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/58 · tip `2cfa5fd`
- 实施上下文：`cursor-author.p2-ref-stage-trace-01`
- 作者测试：
  - `python -B tools/verify_stage_trace.py` → 13 stages，16 edges，4 forbidden，`legal_edge_samples=3`，`illegal_edge_rejections=4`
  - `python -m unittest discover -s product/tests -p test_*.py` → **249** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - 证据：`docs/engineering/evidence/P2-REF-STAGE-TRACE-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU metadata only；无 HDMI/legal/OBS/相机真链；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-stage-trace-01.r58`；reviewed tip `faee776`；`P2-REF-STAGE-TRACE-01-independent-review.md`；evidence `P2-REF-STAGE-TRACE-01-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-stage-trace-01.q58`；tip `680efad`；`P2-REF-STAGE-TRACE-01-qa.md`；evidence `P2-REF-STAGE-TRACE-01-qa.json`；decision=pass，`open_findings=0`；审查 `P2-REF-STAGE-TRACE-01-review.json` 未改。
- 合并/发布授权：pending
- 未验证项与交接：相机→Magewell→OBS 真链；P2 Gate 全项；`isolation_pass`；F05。