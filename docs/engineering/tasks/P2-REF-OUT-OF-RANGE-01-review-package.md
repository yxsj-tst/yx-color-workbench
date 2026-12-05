# P2-REF-OUT-OF-RANGE-01 审查包

- 任务：`P2-REF-OUT-OF-RANGE-01.md`
- 分支：`codex/p2-ref-out-of-range-01`
- 实施上下文：`cursor-author.p2-ref-out-of-range-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：注册表 loader、8 stage 行为枚举、20 probe 是否只调用既有 stage API 且无新颜色数学。
2. 阶段边界：metadata + probe；**不**声称端到端链或硬件；**不**改写 stage 模块公式。
3. stage-trace：`out_of_range` 阶段与 `out_of_range_registry` path；无虚假 RGB 链边。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、硬件链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/out-of-range-v0.1.json`
- `python -B tools/verify_out_of_range.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`
- `python -B tools/verify_stage_trace.py`