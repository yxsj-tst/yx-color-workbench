# P2-REF-OUT-OF-RANGE-02 超范围注册表扩展（交付预乘 / 显示 over）

状态：review（作者实现完成；独立 review / QA pending）

- 用户/问题与可观察目标：闭合 `P2-REF-OUT-OF-RANGE-01` 交接留下的 **交付预乘 / 显示 over** OOR 缺口；扩展 `out-of-range/v0.1` 以 probe-only 调用既有 `delivery-premultiply` / `display-over` API；**不**发明颜色数学；**不**关闭 P2 Gate / 外观 Gate；**不**触 F05。
- 范围与非目标：
  - 范围：`tests/reference/out-of-range-v0.1.json`、`tools/out_of_range.py`（`reject_invalid_mode`）、`tools/verify_out_of_range.py`、`product/tests/test_out_of_range.py`、诚实文档追加、任务卡与作者证据。
  - 非目标：新 policy 模块；stage-trace 改动；全 25 stage 穷尽；OBS/硬件；`contracts/`；F05；`isolation_pass=true`。
- 产品Gate/授权依据：`docs/04` P2 项 2；负责人 standing gate throughput（不含 F05）。
- 风险：G0（registry + probe 胶合）；无 OBS/设备依赖。
- AC：
  - AC-01：`out-of-range/v0.1` 增补 `delivery_premultiply` 与 `display_over` stage 块（`behaviors` + `probes`）；新增行为枚举 `reject_invalid_mode`；probe 只调既有 API。
  - AC-02：固定 JSON 新增 9 probe（mode/alpha/RGB 拒绝 + `>1` clip）；总 stage=10、总 probe=29。
  - AC-03：`python -B tools/verify_out_of_range.py` 全绿；portable CI / `product/tests` 绿；无 `contracts/`；docs/README 诚实。
  - AC-04：verifier 末行仍为 `stage_status=synthetic_cpu_out_of_range_registry_not_p2_gate_not_hardware`；`honesty.p2_gate` / `hardware_chain` / `isolation_pass` 保持 false。
- 分支/Issue/PR：`codex/p2-ref-out-of-range-02` · https://github.com/yxsj-tst/yx-color-workbench/pull/71 · tip c661a19
- 实施上下文：`cursor-author.p2-ref-out-of-range-02`
- 作者测试：
  - `python -B tools/verify_out_of_range.py` → 10 stage / 29 probe，`reject_probes=13`，`clip_expect_probes=8`，`max_abs_error≈2.22e-15`
  - `python -m unittest discover -s product/tests -p test_*.py` → **313** OK
  - `python -B tools/ci/run_checks.py --suite portable` → pass
  - `python -B tools/verify_stage_trace.py` → 25 stages，17 edges，19 paths
  - 证据：`docs/engineering/evidence/P2-REF-OUT-OF-RANGE-02-author-*-run.txt`（UTF-8）
  - 限制：合成 CPU registry + probe only；无硬件；P2 Gate / isolation / F05 未动；仍非全 stage 穷尽
- 独立review：pass（`cursor-review.p2-ref-out-of-range-02.r71` · tip `4e8793b` · `docs/engineering/tasks/P2-REF-OUT-OF-RANGE-02-independent-review.md` · `docs/engineering/evidence/P2-REF-OUT-OF-RANGE-02-review.json`）
- QA记录/版本/结论：pass（`cursor-qa.p2-ref-out-of-range-02.q71` · tip `f10a3f6` · `docs/engineering/tasks/P2-REF-OUT-OF-RANGE-02-qa.md` · `docs/engineering/evidence/P2-REF-OUT-OF-RANGE-02-qa.json`）
- 合并/发布授权：pending
