# P7-S3 review 包

状态：awaiting_recheck（首次独立审查 `changes_requested`；作者已修 B-01/B-02/B-03/R-01/R-02）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S3.md`
- 首次审查：`docs/engineering/tasks/P7-S3-independent-review.md`
- 精确范围：`product/yx_cwb_s3/`、`product/tests/test_s3_*.py`、`docs/engineering/tasks/P7-S3*`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v
```

## 复核重点

1. B-01：九阶段全表金值。
2. B-02：`snapshot().can_write_obs/preview` 与公开 API 一致；无重复逻辑分叉。
3. B-03：阶段切换不改连接/确认；信号确认前置；ambiguous 清 signal。
4. R-01：断线清 `has_frame`；重连不假 live。
5. R-02：断开构造拒绝带确认/帧。

## 产出要求

追加「## 修复复核」到 `P7-S3-independent-review.md`。不代替 QA 或合并授权。
