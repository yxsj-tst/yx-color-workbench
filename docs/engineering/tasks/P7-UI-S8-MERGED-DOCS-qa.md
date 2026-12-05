# P7-UI-S8-MERGED-DOCS QA

- 版本commit/产物hash、环境：PR #38；实现审查对象 tip `dfd006a5563efeda020e952fe3ba047cad6c876a`；base `4244885ee3405dbcea91e20008d659be80cf155e`。本机 git 只读核对，无构建产物。
- 执行者/独立性：独立 QA；不是 `dfd006a` 的作者（作者 `1997deng-alt`；实现提交上的 `Co-authored-by: Cursor` 不是本 QA 上下文）。本会话同时写了独立审查，两个角色分开记录。`implementation_context` = `cursor-author.p7-ui-s8-mark-merged`；本 QA `context` = `cursor-qa.p7-ui-s8-mark-merged.q38`；同会话审查 `context` = `cursor-review.p7-ui-s8-mark-merged.r38`。三者互不相同。未改产品代码，未改本 PR 实现提交已有文档 diff，未启动 OBS/GPU/UI。审查记录见 `P7-UI-S8-MERGED-DOCS-independent-review.md`；本记录不改那份文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 读 `P7-UI-S8.md` 与 README。状态为 `merged`；含 PR #37 与 `4244885`；保留 `isolation_pass=false` 及 F01–F05 / 客户安装 / 签名未关。 | 任务卡状态 `merged`。合并句：已合并 PR #37 → `main`（`4244885`）；**不构成** `isolation_pass` / F01–F05 / 客户安装 / 签名。未验证项保留。README 开篇 UI-S1..S8 已合入且 `isolation_pass` 仍 false；P7 条含 PR #37 → `4244885`，F01–F05 not_run。 | pass |
| AC-02 | `git diff origin/main...dfd006a --name-only` 不含 `product/` 与 `contracts/`。 | 仅 `README.md` 与 `docs/engineering/tasks/P7-UI-S8.md`、`P7-UI-S8-MERGED-DOCS.md`。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档走查。核对 merged 状态句、PR/commit 引用，以及没有把 F01–F05、客户安装或签名写成已关。无客户数据、无持久化。
- 未测及原因/缺陷关联：未跑 portable/windows CI，未启动 OBS。文档状态不需要新产品测试。开放缺陷 0。
- 当前结论与允许推进范围：QA pass。允许把本证据留在 PR #38。不授权合并、发布或安装。
- 负责人验收/部署授权另行记录：未合并，未发签收评论。