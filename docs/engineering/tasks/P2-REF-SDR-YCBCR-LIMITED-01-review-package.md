# P2-REF-SDR-YCBCR-LIMITED-01 审查包

- 任务：`P2-REF-SDR-YCBCR-LIMITED-01.md`
- 分支：`codex/p2-ref-sdr-ycbcr-limited-01`
- 实施上下文：`cursor-author.p2-ref-sdr-ycbcr-limited-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：BT.709 矩阵与 limited pack/unpack、clip+flag、往返码值 ≤1、向量与 Method B 串联是否由 verifier 覆盖。
2. 阶段边界：并列 **8-bit limited Y′CbCr** 合成 reference；非 OBS 编码、非平台 delivery、非 limited RGB 串联唯一输出。
3. 矩阵与范围：BT.709 系数与 BT.601/709 数字 Y′CbCr 惯例是否文档化；`project_owned` 歧义是否诚实标注。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、OBS 编码或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/sdr-output-ycbcr-limited-v0.1.json`
- `python -B tools/verify_sdr_ycbcr_limited.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`