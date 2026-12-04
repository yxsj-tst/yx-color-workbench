# P7-A2-OBS-FILL review 包

状态：ready_for_independent_review

## 范围

- 原始任务：`docs/engineering/tasks/P7-A2-OBS-FILL.md`
- 精确范围：探活导出工具、证据 JSON、任务卡、README 阶段句
- 非范围：UI 实现、伪造 isolation_pass、客户安装、`contracts/`

## 审查要点

1. 证据是否证明宿主 OBS 探活，而非产品五条已通过。
2. `isolation_authorized=true` 时是否仍 `isolation_pass=false` 且五条 `not_run`。
3. README 是否把探活写成隔离验收通过。
4. 工具是否启动了不该有的客户安装/签名副作用。

## 独立性

写 `P7-A2-OBS-FILL-independent-review.md`。不代替 QA/合并，更不代替 F01–F05 实跑通过。
