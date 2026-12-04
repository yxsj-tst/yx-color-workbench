# P7-A2 review 包

状态：changes_requested（independent review tip 39e8b21；见 P7-A2-independent-review.md）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-A2.md`
- 精确范围：`product/yx_cwb_a2/`、`product/tests/test_a2_*.py`、`docs/engineering/tasks/P7-A2*`
- 依据：docs/119 §2.1、A1 catalog、docs/116 §6、docs/117

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_a2_*.py" -v
```

## 审查重点

1. AC-01：F01–F05 与 A1 FUNCTIONAL_IDS 对齐；均 requires_obs。
2. AC-02：无授权 pass 拒绝；缺必填证据拒绝。
3. AC-03：全 not_run 导出后工程就绪，非 isolation_pass。
4. AC-04：授权全 pass 可 isolation_pass；客户安装仍 false。
5. 越界：无 OBS 启动/杀进程/真实安装；无 `contracts/`；不宣称 §2.1 已通过。

## 建议变异

- 去掉 pass 的 isolation_authorized 检查
- 允许缺 `binding_id` 仍 F01 pass
- PROCEDURE_IDS 少一条
- `mark_all_not_run` 后仍导出 isolation_pass（经 A1）
- 未 begin 仍允许 export

## 产出要求

写 `P7-A2-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
