# P7-S5 review 包

状态：awaiting_independent_review

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S5.md`
- 精确范围：`product/yx_cwb_s5/`、`product/tests/test_s5_*.py`、`docs/engineering/tasks/P7-S5*`
- 依据：docs/117、docs/116 §5、docs/119 §1 S5；复用 S2 `grade_state.v0`

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_s5_*.py" -v
```

## 审查重点

1. AC-01：ZIP 布局 + 外置 sha256 匹配。
2. AC-02：B01 缺 required LUT、B02 篡改 grade、B05 未来 schema。
3. AC-03：推流阻止创建/恢复；跨设备/缺源拒绝。
4. AC-04：恢复点；半写入中断回滚（B06）。
5. 越界：无 OBS/UI；无 `contracts/`；不宣称客户安装。

## 产出要求

写 `P7-S5-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
