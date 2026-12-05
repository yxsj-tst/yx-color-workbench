# P2-REF-SDR-QUANT-LIMITED-01 审查包

- 任务：`P2-REF-SDR-QUANT-LIMITED-01.md`
- 分支：`codex/p2-ref-sdr-quant-limited-01`
- 实施上下文：`cursor-author.p2-ref-sdr-quant-limited-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：pack/unpack 公式、clip+flag、往返码值 ≤1、向量与 Method B 串联是否由 verifier 覆盖。
2. 阶段边界：明确 **8-bit limited RGB** 合成 reference；非 Y′CbCr、非平台 encode、非 OBS 实测。
3. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、HLG 硬件或 F05。
4. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。
5. `method-b-anchor-profile` pipeline 复用是否只读 import，未静默改 profile 常数。

## 证据入口

- `tests/reference/sdr-output-quant-limited-v0.1.json`
- `python -B tools/verify_sdr_output_quant_limited.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`