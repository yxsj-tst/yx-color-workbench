# P2-REF-REFERENCE-WHITE-01 审查包

- 任务：`P2-REF-REFERENCE-WHITE-01.md`
- 分支：`codex/p2-ref-reference-white-01`
- 实施上下文：`cursor-author.p2-ref-reference-white-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：命名锚、`describe_anchors()` 重算、缩放拒绝语义、Method B pipeline **只读**引用是否由 verifier 与单元测试覆盖。
2. 阶段边界：合成 CPU **metadata/锚点**；**不**修改 method-b profile；**不**声称 ITU 唯一 Method B 或 ~78 cd/m² 与 γ=1.03 公式强行一致。
3. stage-trace：`reference_white` 在 HLG Method B anchor path 上为登记边；其它 HLG path 不变。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、硬件链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/reference-white-v0.1.json`
- `python -B tools/verify_reference_white.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`