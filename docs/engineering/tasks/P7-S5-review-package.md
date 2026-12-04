# P7-S5 review 包

状态：awaiting_recheck（首次独立审查 `changes_requested`；作者已修 B-01/B-02，并同批钉 R-01..R-04）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S5.md`
- 首次审查：`docs/engineering/tasks/P7-S5-independent-review.md`
- 精确范围：`product/yx_cwb_s5/`、`product/tests/test_s5_*.py`、`docs/engineering/tasks/P7-S5*`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s5_*.py" -v
```

## 复核重点

1. B-01：install / context / filter / source 任一不匹配 → `device_mismatch`，无恢复点。
2. B-02：包内 migrations 不能自证；`grade_state=9` + 自声明迁移仍 `future_schema`，不建恢复点。
3. 同批：recording 阻止恢复；资源内容哈希；崩溃脏写后 `current_grades` 回恢复点；坏 sidecar 的 `begin_restore`。

## 产出要求

追加「## 修复复核」到 `P7-S5-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
