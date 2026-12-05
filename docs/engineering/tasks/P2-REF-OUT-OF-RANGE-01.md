# P2-REF-OUT-OF-RANGE-01 超范围策略注册表

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `docs/04` P2 项 2 中 **超范围策略** 缺口；定义 `out-of-range/v0.1` 跨 stage 注册表（reject vs clip+flag vs preserve-no-clamp）并由 probe 调用既有 stage API 交叉核对；**不**发明颜色数学；**不**关闭 P2 Gate、**不**声称硬件/OBS、**不**触 F05。
- 范围与非目标：
  - 范围：`tools/out_of_range.py`、`tools/verify_out_of_range.py`、`tests/reference/out-of-range-v0.1.json`、stage-trace 登记 `out_of_range`、`tools/ci/checks.json`、`product/tests`、诚实文档追加。
  - 非目标：P2 Gate；OBS/相机/HDMI 真链；修改各 stage 颜色公式；`isolation_pass=true`；`contracts/`；F05/签名/客户安装。
- 产品Gate/授权依据：`docs/04` P2 项 2「超范围策略」；负责人 implement→PR 授权（不含独立 review/merge）。
- 风险：G0（metadata + probe 胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`out-of-range/v0.1` — `load_out_of_range_registry` / `validate_registry` / `describe_out_of_range_registry`；每 stage `behaviors` + `probes`；行为枚举与 spec 一致。
  - AC-02：固定 JSON 登记 8 个已有 stage（range-expand、bt709-oetf、slog2/3-normalize、alpha-policy、sdr-output-quant-limited、color-superwhite、scinetone-look）；20 probe 覆盖 reject / clip+flag / preserve / passthrough alpha；verifier 只调既有 API。
  - AC-03：`checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/`docs/08`/README 诚实；无 `contracts/`；README **不**标 P2 Gate 通过。
  - AC-04：JSON `synthetic_cpu_out_of_range_registry_not_hardware_not_p2_gate`；verifier 末行 `stage_status=synthetic_cpu_out_of_range_registry_not_p2_gate_not_hardware`；stage-trace 登记 `out_of_range` 与 `out_of_range_registry` path。
- 分支/Issue/PR：`codex/p2-ref-out-of-range-01` · https://github.com/yxsj-tst/yx-color-workbench/pull/61 · tip `a3d35ee`
- 实施上下文：`cursor-author.p2-ref-out-of-range-01`
- 作者测试：
  - `python -B tools/verify_out_of_range.py` → 20/20 probe（8 stage），`reject_probes=7`，`clip_expect_probes=8`，`max_abs_error=2.22e-15`
  - `python -m unittest discover -s product/tests -p test_*.py` → **271** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）
  - `python -B tools/verify_stage_trace.py` → 16 stages，17 edges，10 paths
  - 证据：`docs/engineering/evidence/P2-REF-OUT-OF-RANGE-01-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU registry + probe only；无硬件；P2 Gate / isolation / F05 未动
- 独立review：`cursor-review.p2-ref-out-of-range-01.r61`；reviewed tip `6a9c90f`；`P2-REF-OUT-OF-RANGE-01-independent-review.md`；evidence `P2-REF-OUT-OF-RANGE-01-review.json`；decision=pass，open_findings=0（作者 portable/unittest/verifier 证据 UTF-8；审查者 portable CI / unittest / verifier / stage-trace 绿；AC-01–04 pass）。
- QA记录/版本/结论：独立 QA `cursor-qa.p2-ref-out-of-range-01.q61`；QA tip `8d7a92e`；`P2-REF-OUT-OF-RANGE-01-qa.md`；evidence `P2-REF-OUT-OF-RANGE-01-qa.json`；decision=pass，`open_findings=0`（QA 复跑 verifier 20/20、unittest 271 OK、portable CI pass、stage-trace 16/17/10；`review.json` 未改）。
- 合并/发布授权：pending
- 未验证项与交接：全链 CPU double reference 仍 open；显示合成与交付预乘；OBS/相机硬件标签；P2 Gate 全项；`isolation_pass`；F05。