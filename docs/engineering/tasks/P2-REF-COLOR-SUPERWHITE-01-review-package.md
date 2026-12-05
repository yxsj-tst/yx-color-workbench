# P2-REF-COLOR-SUPERWHITE-01 审查包

- 任务：`P2-REF-COLOR-SUPERWHITE-01.md`
- 分支：`codex/p2-ref-color-superwhite-01`
- 实施上下文：`cursor-author.p2-ref-color-superwhite-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：`color-superwhite/v0` 三分支（in-range / neutral SW / colored SW）、`chroma_reduced`、非法 HLG 拒绝是否由 verifier 与向量覆盖。
2. 复用边界：`verify_method_b_anchor_profile` 仅 import 矩阵/tone/gamut-hard；in-range 向量与 anchor 重算一致。
3. 诚实表述：**不是** ITU 规范、**不是**外观 Gate、**不**关闭 P2；审定套件输入域未放宽。
4. 无 `contracts/`；`checks.json` 仅增 portable validator。
5. 不把策略伪装为 HLG 采集或 OBS 输出证据。

## 证据入口

- `tests/reference/color-superwhite-v0.json`
- `python -B tools/verify_color_superwhite.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`