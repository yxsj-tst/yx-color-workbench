# P2-REF-DELIVERY-PREMULTIPLY-01 审查包

- 任务：`P2-REF-DELIVERY-PREMULTIPLY-01.md`
- 分支：`codex/p2-ref-delivery-premultiply-01`
- PR：https://github.com/yxsj-tst/yx-color-workbench/pull/68
- 实施上下文：`cursor-author.p2-ref-delivery-premultiply-01`
- 审查上下文：`cursor-review.p2-ref-delivery-premultiply-01.r68`
- tip：审查 `0ac72d6da5a3a597444617b1e6d501ad72a634f3`

## 审查要点

1. AC-01..AC-04：`delivery-premultiply/v0.1` 是否仅编排 `alpha-policy/v0.1` 的 passthrough / premultiply / unpremultiply；`limited_pack_carries_alpha=false`；`display_over=false`。
2. 向量与非法输入：6/6 + `bad_mode` + `negative_alpha`；verifier 与 `product/tests/test_delivery_premultiply.py` 一致。
3. 诚实表述：**不是** OBS 纹理交付、**不是**显示 over、**不**关闭 P2 Gate；**不**声称 `isolation_pass` 或 F05。
4. `stage-trace/v0.1` 登记 `delivery_premultiply` 与 `delivery_premultiply_executable`；portable CI 含新 verifier。
5. 作者 `author-*-run.txt` 须为 UTF-8（非 FF FE）；审查者须独立复跑 verifier / unittest / portable / stage-trace。

## 证据入口

- `tests/reference/delivery-premultiply-v0.1.json`
- `python -B tools/verify_delivery_premultiply.py`
- `python -B tools/ci/run_checks.py --suite portable`
- `python -m unittest discover -s product/tests -p test_*.py`
- `python -B tools/verify_stage_trace.py`
- `docs/engineering/evidence/P2-REF-DELIVERY-PREMULTIPLY-01-review.json`
- `docs/engineering/tasks/P2-REF-DELIVERY-PREMULTIPLY-01-independent-review.md`
- 审查者复跑日志：`docs/engineering/evidence/P2-REF-DELIVERY-PREMULTIPLY-01-independent-review-*-run.txt`