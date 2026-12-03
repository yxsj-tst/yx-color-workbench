# P7-S3 review 包

状态：awaiting_recheck（`5fbe6f6` 复核仍 `changes_requested`：B-03/M7/M11；作者已再钉阶段切换与断线确认信号测试）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S3.md`
- 首次审查：`docs/engineering/tasks/P7-S3-independent-review.md`
- 精确范围：`product/yx_cwb_s3/`、`product/tests/test_s3_*.py`、`docs/engineering/tasks/P7-S3*`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v
```

## 复核重点

1. B-03 残留：断线+已确认目标时 `set_signal_confirmed(True)` 必须拒绝（杀 M7）。
2. B-03 残留：断线壳 `select_stage` 不得把 `connected` 写成 True（杀 M11）。
3. B-03 残留：全确认 6→2→6 往返保持 confirms 与 `can_write_obs=ok`。
4. 既有关闭项（B-01/B-02/R-01/R-02）勿回退。

## 产出要求

追加「## 修复复核」到 `P7-S3-independent-review.md`。不代替 QA 或合并授权。
