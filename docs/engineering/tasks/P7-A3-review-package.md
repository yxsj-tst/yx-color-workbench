# P7-A3 review 包

状态：reviewed（tip `eb5e695` 修复复核；见 `P7-A3-independent-review.md`）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-A3.md`
- 精确范围：`product/yx_cwb_a3/`、`product/tests/test_a3_*.py`、`docs/engineering/tasks/P7-A3*`
- 依据：docs/119 §2.2、A1/A2、README 客户安装另授权

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_a3_*.py" -v
```

## 审查重点

1. AC-01：健康导出只能是 `engineering_ready`，功能全 `not_run`，无 isolation_pass。
2. AC-02：CI 假 / 禁路径阻止导出。
3. AC-03：缺验收包阻止导出。
4. AC-04：写盘拒绝 `isolation_pass=true`。
5. 越界：无 OBS 启动；无 `contracts/`；不改 A1/A2 裁决；不宣称 §2.1 已通过。

## 建议变异

- 导出时硬编码 `isolation_authorized=True`
- 跳过 `mark_all_not_run`，直接空功能导出
- 去掉 CI fail 时的 `engineering_ready` 校验
- 允许 `write_*` 写入 `isolation_pass=True`
- `ACCEPTANCE_PACKAGES` 去掉 `yx_cwb_a2`

## 产出要求

写 `P7-A3-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
