# P2-REF-RANGE-EXPAND-01 审查包

- 任务：`P2-REF-RANGE-EXPAND-01.md`
- 分支：`codex/p2-ref-range-expand-01`
- 实施上下文：`cursor-author.p2-ref-range-expand-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：full/narrow 公式、8/10-bit、below/above 标志、不 clamp、拒绝语义是否由 verifier 与单元测试覆盖。
2. 阶段边界：合成 CPU **输入** range expand；**非** Y′CbCr decode；**非** `sdr-output-quant` / Y′CbCr **交付打包**。
3. 串联顺序：文档是否诚实说明典型下游（bt709-oetf 逆 / S-Log normalize）且 verifier 不自动串联 encode/量化。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、相机/HDMI/OBS 真链或 F05；S-Cinetone 仍无逆曲线。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/range-expand-v0.1.json`
- `python -B tools/verify_range_expand.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`