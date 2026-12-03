# P7-S1 review 包（待独立执行）

状态：pending（缺独立执行者；作者自审见 `P7-S1-self-review.md`）

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S1.md`
- 设计/授权：`docs/119-p7-implementation-approval-pack.md` §1 S1
- 精确范围（建议）：
  - `product/yx_cwb_s1/`
  - `product/tests/test_s1_*.py`
  - `docs/engineering/tasks/P7-S1*.md`
- 实现 tip：`2641ad885cdb37342802ea87fce4e179eb75f0d0`
- S1 三连提交：`e79d118` / `14976d3` / `2641ad8`
- 作者验证：`docs/engineering/tasks/P7-S1-verification.txt`
- 对比命令（只看产品切片）：

```powershell
git diff --stat e79d118^..2641ad8 -- product docs/engineering/tasks/P7-S1.md docs/engineering/tasks/P7-S1-self-review.md docs/engineering/tasks/P7-S1-verification.txt docs/engineering/tasks/P7-S1-review-package.md
python -B -m unittest discover -s product/tests -p "test_*.py" -v
```

## 审查重点

1. AC-01…AC-04 是否都被测试钉住，无“假绿”。
2. 权限是否永不来自请求 JSON；写门禁 reason 是否稳定且不泄观测。
3. 重试/冲突/query 错 hash/重建服务是否 fail-closed。
4. 非目标是否被越界实现（OBS I/O、真实 restore、UI）。
5. PR 相对 `main` 过大：审查结论应限定 S1 文件，勿把整 PR 历史 diff 当成 S1 产品变更。

## 产出要求

按 `docs/engineering/templates/review.md` 填写；角色标 `independent`；结论 `pending | changes_requested | reviewed`。不代替 QA 或合并授权。
