# P7-UI-S7-MERGED-DOCS QA

- 版本commit/产物hash、环境：PR #36 tip `39311cf`（含独立 review 记录）；实现审查对象 tip `950501b285356220355416ecce5029b6d378b6cd`；base `6dc113ef6814e6afe92638faafa34e532d827750`。本机 git 只读核对，无构建产物。
- 执行者/独立性：`cursor-qa.p7-ui-s7-mark-merged.q36`；independent。implementation `cursor-author.p7-ui-s7-mark-merged`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 读 `P7-UI-S7.md` 与 README。状态为 `merged`；含 PR #35 与 `6dc113e`；保留 `isolation_pass=false` 及 F01–F05 / 客户安装未关。 | 任务卡状态 `merged`。合并句：已合并 PR #35 → `main`（`6dc113e`）；**不构成** `isolation_pass` / F01–F05 / 客户安装。未验证项：F01–F05 not_run、`isolation_pass` 仍 false。README 开篇 UI-S1..S7 已合入且 `isolation_pass` 仍 false；P7 条含 PR #35 → `6dc113e`，F01–F05 not_run。 | pass |
| AC-02 | `git diff origin/main...HEAD --name-only` 不含 `product/` 与 `contracts/`。 | 仅 `README.md` 与 `docs/engineering/**`（含 S7 任务卡、MERGED-DOCS 卡、独立 review/QA 记录）。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档走查。核对 merged 状态句、PR/commit 引用，以及没有把 F01–F05 或客户安装写成已关。无客户数据、无持久化。
- 未测及原因/缺陷关联：未跑 portable/windows CI，未启动 OBS。文档状态不需要新产品测试。开放缺陷 0。
- 当前结论与允许推进范围：QA pass。允许把本证据留在 PR #36。不授权合并、发布或安装。
- 负责人验收/部署授权另行记录：未合并，未发签收评论。