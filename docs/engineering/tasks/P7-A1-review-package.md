# P7-A1 review 包

状态：reviewed（见 P7-A1-independent-review.md；QA pass 见 P7-A1-qa.md）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-A1.md`
- 精确范围：`product/yx_cwb_a1/`、`product/tests/test_a1_*.py`、`docs/engineering/tasks/P7-A1*`
- 依据：docs/119 §2、§2.3 非验收；docs/116 禁私有路径/清单

```powershell
git fetch origin main
python -B -m unittest discover -s product/tests -p "test_a1_*.py" -v
```

## 审查重点

1. AC-01：F01–F05 / E01–E03 / N01–N03 与 S1–S6 包清单钉住。
2. AC-02：禁路径、缺包、CI 未绿会 fail；健康仓库可工程 all_pass。
3. AC-03：无 `isolation_authorized` 不能记功能 pass；此时最高 `engineering_ready`。
4. AC-04：`isolation_pass` 仅授权+全 pass；N 项不能冒充；`customer_install_authorized` 恒 false。
5. 越界：无 OBS/杀进程/真实安装；无 `contracts/`；不宣称 §2 隔离验收或客户安装已通过。

## 建议变异

- 去掉「功能 pass 需 isolation_authorized」
- `engineering_ready` 时仍返回 `isolation_pass=true`
- 允许 `record_functional("N01", pass=...)`
- 缺 `yx_cwb_s6` 仍 E03 pass
- 禁路径扫描不识别 `review/runtime-private/`

## 产出要求

写 `P7-A1-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权。
