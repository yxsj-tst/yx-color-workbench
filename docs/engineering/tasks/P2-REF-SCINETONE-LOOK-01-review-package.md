# P2-REF-SCINETONE-LOOK-01 审查包

- 任务：`P2-REF-SCINETONE-LOOK-01.md`
- 分支：`codex/p2-ref-scinetone-look-01`
- 实施上下文：`cursor-author.p2-ref-scinetone-look-01`
- tip：以 PR head 为准

## 审查要点

1. AC-01..AC-04：identity 路径、clip+flag、非法拒绝、`working_domain=not_applicable_no_published_inverse` 是否由 verifier 与 JSON 覆盖。
2. 阶段边界：合成 CPU **look 输入** reference；**非** scene-linear 逆；**非** Log/HLG；**非** BT.709 OETF 逆充当 S-Cinetone。
3. 来源标注：Sony help 描述 vs **无 published inverse**；`future_measured_transform` 新 policy 声明。
4. 必填诚实表述：文档/README **不**声称 P2 Gate 关闭、`isolation_pass`、相机/HDMI/OBS 真链或 F05。
5. 无 `contracts/` 改动；`checks.json` 仅增 portable validator；`bt709-oetf-v0.1.json` 仅 `s_cinetone` 指针。

## 证据入口

- `tests/reference/scinetone-look-v0.1.json`
- `python -B tools/verify_scinetone_look.py` 原始输出
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`