# P7-ADR-0008 review 包

状态：reviewed（independent；见 `P7-ADR-0008-independent-review.md`；不代替 QA/合并/ADR 接受）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-ADR-0008.md`
- 精确范围：`docs/adr/0008-workbench-ui-toolkit.md`、`docs/engineering/tasks/P7-ADR-0008*`、README 阶段句
- 依据：docs/119 §5.5、docs/110、docs/116、ADR 0007

```powershell
git fetch origin main
git diff --name-only origin/main...HEAD
Select-String -Path docs/adr/0008-workbench-ui-toolkit.md -Pattern "status: proposed"
python -B -m unittest discover -s product/tests -p "test_*.py" -q
```

## 审查重点

1. AC-01：`status: proposed`；Qt/PySide6 提案清楚；未写成 accepted。
2. AC-02：与 P5/P6/0007 相容；否决 Electron 默认与 HTML 升交付。
3. AC-03：无 isolation_pass / 客户安装 / OBS 已通过 / 供应商已选定宣称。
4. AC-04：无 `product/`、`contracts/` 改动。
5. 越界：未实现 UI；未启动 OBS；未购证。

## 建议核对（文档变异思维）

- 若把 `status` 改成 `accepted` 是否会与任务卡「未接受」冲突（应在审查中指出当前为 proposed 才合格）
- 若删掉「不授权 OBS/安装」句，是否越权
- 若把 HTML 原型写成产品默认壳，是否违反 P5

## 产出要求

写 `P7-ADR-0008-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权，更不代替负责人接受 ADR。
