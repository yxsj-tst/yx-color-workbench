# P2-REF-BT709-OETF-01 审查包

- 任务：`P2-REF-BT709-OETF-01.md`
- 分支：`codex/p2-ref-bt709-oetf-01`
- 实施上下文：`cursor-author.p2-ref-bt709-oetf-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：ITU-R BT.709-6 OETF/逆 OETF 分支（`L≥0.018` 幂支；`V_cut=0.081`）、clip+flag、往返、breakpoint 向量是否由 verifier 覆盖。
2. 阶段边界：合成 CPU **传输 OETF** reference；**非** BT.1886 Method B 显示 EOTF；**非** limited Y′CbCr；**非** S-Cinetone 逆曲线。
3. 来源标注：published ITU 公式 vs INFERENCE clip；`s_cinetone` 诚实字段。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、相机/HDMI/OBS 真链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator。

## 证据入口

- `tests/reference/bt709-oetf-v0.1.json`
- `python -B tools/verify_bt709_oetf.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`