# 工程执行制度

适用于Codex与人工，工程基线任务为[ENG-001](tasks/ENG-001.md)。产品章程与P0–P7仍按原记录，当前F04尚未开始；本制度不构成产品实现/发布批准。

## 任务流

`proposed → ready → in_progress → review → qa → ready_to_merge → merged → released`

状态属于一个具体版本。修改后受影响的review/QA退回待复核；merged不等于released。每项任务使用GitHub Issue，离线时用[任务模板](templates/task.md)和本地任务号，发布后互链，保持一处权威验收条件。

| 环节/职责 | 必须有的产物 | 完成条件 |
|---|---|---|
| BA | 用户/问题、流程、范围、非目标、带编号的AC | 输入输出和失败出口可检验；业务/范围变化由负责人决定 |
| 设计 | 改动接缝、状态owner、异常/兼容/回退、交互影响 | 与AC对应；重要持久决定写现有docs/adr，冻结契约变更先审定 |
| 实现 | 一个任务分支、聚焦diff | 可审阅并能追溯到AC，不混入顺手优化 |
| 作者测试 | 本地CI、针对性测试、原始输出/环境 | 通过或明确未测/原因；失败不能改阈值掩盖 |
| 独立review | 对照原需求和diff的审查记录 | 独立上下文或合格人工执行；问题解决，版本精确 |
| QA | AC→步骤→实际结果矩阵 | 按风险覆盖正常/异常/回归；未执行保持待办 |
| 合并 | PR、精确head、CI/review/QA结论 | 用户授权；高风险/P4签收不能由作者自动批准 |
| 发布/CD | 版本、来源SHA、产物hash、验收、批准、回滚 | 见[交付规则](releases.md)，未达Gate保持关闭 |

负责人决定产品价值、现场观感、范围/预算与发布；Codex负责日常分析、实现、检查、修复和证据整理，例行技术选择自主完成。未获独立审查授权时完成作者工作并留下待审记录，不伪造第二位审查者。

## Ready / Done

Ready：任务范围、AC、风险、设计/依赖、测试办法齐全；需要业务决策的冲突已解决。需求探索本身可以单独成任务，不能装作编码需求已ready。

Done：AC逐条有证据；CI与所需实机测试通过；独立review/QA完成；文档/兼容/回退齐备；批准后合并。只完成作者实现时叫“待审”，不能关闭需求。发布另签。

风险、测试深度见[testing](testing.md)，分支与PR见[version-control](version-control.md)，独立审查见[review](review.md)。每项都有环节，文档改动无需编造GPU实验，渲染/协议/恢复不能只靠单测。

## 当前平台落实状态（2026-11-30读取）

- 私有仓库，main已有初始基线；当前工程改动在任务分支。
- Actions已启用；本分支准备CI工作流，提交前云运行仍未验证。
- 分支保护GET返回403：`Upgrade to GitHub Pro or make this repository public to enable this feature.` 因此required checks/review的服务器强制未启用。保留私有状态；不自动购买套餐或改公开。
- 当前按流程人工核对后授权合并；这不能技术阻止有权限的人绕过。可用套餐确定后再按[version-control](version-control.md)启用并核实保护规则。
- 发布/部署流水线未启用；P6/P7及签名/安装/回滚条件具备后再建设，不能以空跑workflow声称CD完成。

平台依据：[protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)、[Actions安全](https://docs.github.com/en/actions/reference/security/secure-use)。平台能力随套餐变化，实施时重新核实。


### 2026-11-30 更新：本轮发布工程分支

用户已批准提交/推送并开草稿PR，且允许后续例行任务自主提交。此授权不包含合并、发布和安装。CI配置将在任务分支运行；实际结果及对应head以PR证据记录，独立review/QA另签。


### 2026-11-30 更新：云CI作业未启动

工程分支已发布为 [草稿PR #1](https://github.com/1997deng-alt/yx-color-workbench/pull/1)。GitHub因账号付款或消费额度问题在runner启动前拒绝作业，云测试尚未执行；详情见 [ENG-001平台原文](tasks/ENG-001-cloud-attempt-2026-11-30.json)。此阻塞与分支保护套餐限制分别记录。本机验证通过仍有效，但不能代替云执行或独立review/QA；当前不具备Done/合并条件。


### 2026-11-30 更新：CI恢复与ENG-002

仓库已转移到组织 [yxsj-tst/yx-color-workbench](https://github.com/yxsj-tst/yx-color-workbench)，仓库ID未变。ENG-001当前head df84691的PR/push CI第2次尝试均5/5成功；前文账单失败是历史状态，分支保护套餐限制仍未解除。继续[ENG-002](tasks/ENG-002.md)建立[只读合并前检查](merge-preflight.md)，原有review/QA/用户合并授权不省略。
