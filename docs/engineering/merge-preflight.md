# 合并前只读检查 v1

任务：[ENG-002](tasks/ENG-002.md)。这是Codex执行流程的检查器，不是GitHub服务器保护，不提供merge命令，也不购买套餐、修改仓库可见性或发布安装。

## 检查内容

- 固定仓库ID（1476713231）、PR与main目标、内部codex分支、当前head/base、可合并性及base已包含在head中。
- 无未解决review thread、无有效changes requested；已有GitHub强制review条件也必须满足。
- 当前PR/head/base关联的最新pull_request CI；只认`.github/workflows/ci.yml`，`tools/ci/merge_policy.py` 的 `JOB_STEPS` 所列job及各自关键步骤都须实际success。使用最新run和固定attempt，不能拿旧绿色覆盖新失败，也不接受手工发布的同名status。
- 独立review与QA的负责人签收：固定账号ID346099235（1997deng-alt），评论须属于该PR，正文严格绑定head/base、任务、实施/评估上下文和报告SHA256。
- 报告从该head的GitHub文件读取（docs/engineering/evidence/*.json）；检查role、独立上下文、通过结论、零未解决问题及AC证据。作者自检/本地passed文件不作为替代。
- 合并意向签收额外绑定两条具体签收评论的ID与原始正文hash；评论被编辑、版本变更或授权缺失即拒绝。
- 请求带no-cache头，全部状态重新读取并比较；期间head/base、CI attempt、签收、讨论等变化即blocked。API错误/无法判断也blocked，不用缓存放行。

成功只返回`eligible_for_manual_merge`，从不执行合并；退出0表示本次快照资料齐备，退出2表示blocked或不可读取。代码没有--merge/--approve/--force/--snapshot开关。

## 信任边界

负责人签收是**责任声明**。GitHub只能证明评论由该账号发布，无法分辨同一凭据背后是人还是Codex，也不能证明独立上下文实际工作过、报告完整覆盖业务需求。负责人须核实真实review/QA和AC覆盖；代理不得自行签收或编造授权，只能依负责人明确指令发布其签收。

脚本核对报告AC项均为pass、review/QA项集合一致；不接受not_run/skip/blocked或模板pending。它不自动理解任务文字，完整性仍由独立审查和负责人负责。聊天中更新的撤销/限制优先；已发布签收的机器撤销应编辑/删除原评论，不依赖新增一条无结构口头回复。

执行检查器必须使用已审定的可信版本，不能运行待审分支自己修改的脚本来给自身授权。当前v1本身尚待独立review/QA，实际PR演示仅为作者验证。拥有仓库管理权限的人仍可能绕过本流程；检查与手工合并间也存在竞态，执行前必须再核对head和当前用户授权。付费服务器保护仍未启用。

## 操作

先运行不带任何签收ID的只读诊断：

```powershell
python -B tools/ci/merge_preflight.py --pr 1
```

缺签收时预期exit 2，不能因为已有CI绿色就合并。完成独立review/QA报告并提交后，负责人逐项核实，使用[未签收模板](templates/merge-attestations.json)在PR发布结构化签收。模板本身decision=pending、空AC和0评论ID，不能通过门禁；此工具不会发布评论。

每条GitHub评论正文必须是第一行`<!-- yx-cwb-gate:v1 -->`，下一行开始为一个严格JSON对象（无代码围栏/额外正文）。review和QA context须彼此不同，并不同于implementation_context；这是待负责人核实的上下文标识，不能只改名字伪造独立工作。

```powershell
python -B tools/ci/merge_preflight.py --pr 1 --review-comment 真实评论ID --qa-comment 真实评论ID --authorization-comment 真实评论ID
```

先提供review/QA ID可得到`signoff_references`（真实正文hash），负责人可据此绑定授权评论；输出hash不是授权。角色报告路径/内容必须实际存在于当前head，修改报告或提交后旧签收失效。

## 当前依赖

ENG-001草稿PR #1的云CI已通过，但独立review/QA及合并授权仍缺。ENG-002暂为基于ENG-001的堆叠草稿PR，base不是main也会blocked；父PR批准合并后再显式调整目标并重新检查CI/版本，不自动合并父PR。

实现依据：[GitHub workflow runs API](https://docs.github.com/en/rest/actions/workflow-runs)、[issue comments API](https://docs.github.com/en/rest/issues/comments)。CLI只使用GET与固定只读GraphQL query；最低所需权限为读取仓库/PR/Actions，不需要仓库写权限。
