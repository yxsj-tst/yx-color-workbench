# P7-S4 review 包

状态：awaiting_recheck（首次独立审查 `changes_requested`；作者已修 B-01/B-02，并同批钉 R-02/R-03/R-04）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S4.md`
- 首次审查：`docs/engineering/tasks/P7-S4-independent-review.md`
- 精确范围：`product/yx_cwb_s4/`、`product/tests/test_s4_*.py`、`docs/engineering/tasks/P7-S4*`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v
```

## 复核重点

1. B-01：手工坏字节（magic / header_size / version）→ `unpack_header` 拒；`availability` → `invalid_header`。
2. B-02：单边宽/高为 0 → `no_frame`；`short_edge=0` 经 pack/unpack 保留。
3. 建议同批：未知 flags/reserved、默认 2000ms 超时、整数上界。
4. 既有关闭项（M1–M5）勿回退。

## 产出要求

追加「## 修复复核」到 `P7-S4-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
