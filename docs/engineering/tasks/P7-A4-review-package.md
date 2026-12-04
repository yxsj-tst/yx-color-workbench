# P7-A4 review 包

状态：reviewed（independent；见 `P7-A4-independent-review.md`；不代替 QA/合并）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-A4.md`
- 精确范围：`product/yx_cwb_a4/`、`product/tests/test_a4_*.py`、`docs/engineering/tasks/P7-A4*`
- 依据：docs/119 §6.3、docs/116 未签名禁入客户机

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_a4_*.py" -v
```

## 审查重点

1. AC-01：C01–C03 固定；`OWNER_SELECTED_VENDOR_ID is None`；安装/采购/已签名旗标 false。
2. AC-02：未选型时 evaluate 拒绝交付。
3. AC-03：assert 未选型必抛。
4. AC-04：无购证/安装/OBS；无 isolation_pass / 客户安装通过宣称。
5. 越界：无 `contracts/`；不改 A1–A3。

## 建议变异

- 把 `OWNER_SELECTED_VENDOR_ID` 改成 `"C01"`
- `evaluate_customer_delivery` 在未选型时返回 `customer_delivery_allowed=True`
- `assert_customer_artifact_allowed` 在未选型时直接 `return`
- 候选只留 C01/C02（去掉 C03）
- `selection_status` 把 `customer_install_authorized` 设为 True

## 产出要求

写 `P7-A4-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
