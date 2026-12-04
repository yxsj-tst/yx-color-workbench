# P7-ADR-0008-ACCEPT review 包

状态：ready_for_independent_review

## 范围

- 原始任务：`docs/engineering/tasks/P7-ADR-0008-ACCEPT.md`
- 精确范围：`docs/adr/0008-workbench-ui-toolkit.md`、本任务卡族、README 阶段句、docs/119 链接措辞
- 非范围：UI 实现、OBS 五条实跑填证、签名/客户安装、`product/`、`contracts/`

## 审查要点

1. ADR frontmatter 是否为 `accepted`，且正文写清接受日期与「接受 ≠ UI 已交付」。
2. 是否仍否决 Electron 默认壳与 HTML 升交付。
3. README / 任务卡是否冒充 UI 已交付或 `isolation_pass`。
4. diff 是否混入 `product/` 或 `contracts/`。

## 独立性

写 `P7-ADR-0008-ACCEPT-independent-review.md`。结论 `reviewed` 或 `changes_requested`。不代替 QA/合并授权，更不代替 UI 交付或隔离 OBS 验收。
