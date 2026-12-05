# P2-REF-SLOG2-NORMALIZE-01 审查包

- 任务：`P2-REF-SLOG2-NORMALIZE-01.md`
- 分支：`codex/p2-ref-slog2-normalize-01`
- 实施上下文：`cursor-author.p2-ref-slog2-normalize-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：Sony S-Log2 Technical Paper V1.0 IRE 公式与常数是否原样；`Reflection=IRE×0.9` 与 CV→IRE `(CV-64)/876` 是否文档一致；clip+flag 是否标为 INFERENCE；非法输入拒绝。
2. 阶段边界：合成 CPU S-Log2 decode only；非 HDMI/legal；非 OBS/相机实测；与 S-Log3 并列、API 形状对齐。
3. 串联矩阵：只读 import `working-domain-vectors.json`，未改 primaries。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、硬件链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/slog2-normalize-v0.1.json`
- `python -B tools/verify_slog2_normalize.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`