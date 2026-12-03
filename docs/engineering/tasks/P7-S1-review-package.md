# P7-S1 review 包

状态：**reviewed**（修复复核 tip `7c6174a`；见 `P7-S1-independent-review.md` §修复复核）。QA / 合并授权仍 pending。

## 给独立审查者

- 原始任务：`docs/engineering/tasks/P7-S1.md`
- 设计/授权：`docs/119-p7-implementation-approval-pack.md` §1 S1
- 首次独立审查：`docs/engineering/tasks/P7-S1-independent-review.md`（结论 `changes_requested`；阻断 B-1）
- 精确范围：
  - `product/yx_cwb_s1/`
  - `product/tests/test_s1_*.py`
  - `docs/engineering/tasks/P7-S1*.md`
- 对比命令：

```powershell
git fetch origin main
git diff --stat origin/main...HEAD
git diff --name-only origin/main...HEAD
python -B -m unittest discover -s product/tests -p "test_*.py" -v
```

## 复核重点

1. B-1：`target_unconfirmed` 是否被 WriteGate + dispatch 测试钉住（变异删除分支应致失败）。
2. M-1：门禁关闭后同 command 重试是否返回原回执且不重放。
3. L-1：默认写门禁 fail-closed；非 bool 字段拒绝。
4. L-2：请求 JSON 注入权限字段是否 ProtocolError。
5. 先前 `68ea8ea`/`P7-S1-*-qa/review.json` pass 已删除，不得采信。

## 产出要求

追加「## 修复复核」到 `P7-S1-independent-review.md`；结论 `pending | changes_requested | reviewed`。不代替 QA 或合并授权。
