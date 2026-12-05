# P2-REF-STAGE-TRACE-01 审查包

- 任务：`P2-REF-STAGE-TRACE-01.md`
- 分支：`codex/p2-ref-stage-trace-01`
- 实施上下文：`cursor-author.p2-ref-stage-trace-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：阶段字段、唯一 id、role/status 枚举、声明边与禁止边是否由 verifier 与单测覆盖。
2. 阶段边界：合成 CPU **metadata** 注册表；**非**新颜色数学；**非**自动端到端执行；各既有 reference verifier **未**改串联语义。
3. 诚实 applicability：`paths` / `parallel_outputs` / `forbidden_edges` 是否与 docs/05 及各 P2-REF 任务一致（S-Cinetone 不接工作域；quant ∥ ycbcr）。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、相机/HDMI/OBS 真链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/stage-trace-v0.1.json`
- `python -B tools/verify_stage_trace.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`