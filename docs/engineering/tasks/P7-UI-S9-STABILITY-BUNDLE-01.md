# P7-UI-S9-STABILITY-BUNDLE-01 状态与门禁稳定化包

状态：merged（PR #76 → merge commit `5b120a6`；2026-12-09 合入 main；合并前的 review/QA/授权签收与合并门禁记录见本卡末尾「合并记录」）

- 用户/问题与可观察目标：UI-S9 工作树存在产品测试未进入CI、UI运行时保留历史schema、能力判断分散及历史LUT语义风险；目标是在一个权威任务中恢复测试门禁并建立统一GradePlan入口。
- 权威范围：本卡归并并取代 `P7-UI-S9-CANONICAL-STATE-01`、`P7-UI-S9-GRADE-PLAN-01`、`P7-UI-S9-STABILIZE-01` 三张实施子卡的验收状态；子卡保留为历史设计/作者证据，不再作为独立任务签收。
- 范围与非目标：UI构造器升级到v16；GradePlan集中规范状态、中性、空间效果和LUT能力；产品测试进入CI及合并前策略；修复独立review发现。非目标为新增调色工具、改变已定义颜色数学、启动OBS、GPU/设备/安装验证、推送、合并或发布。
- 产品Gate/授权依据：用户连续要求继续优化并授权本地拆分提交；本任务只收紧工程与纯计算边界，不推进P2/P4/P7产品Gate。
- 风险G0/G1/G2及理由：G1；纯Python状态/离线LUT/CI配置。历史schema像素执行通过 `render_state` 保持，不接触OBS和客户状态。
- BA/设计/owner：`WorkbenchUiBridge` 拥有v16运行时状态；S2 `GradePlan` 同时拥有隔离的v16 `state` 与来源schema `render_state`，统一导出能力；workflow和merge policy共同拥有CI准入，workflow成员守卫防漏项，运行时Gate对实际依赖全部失败关闭。
- 兼容/回退：不改grade schema或冻结contracts；v0 LUT边界保持来源schema像素结果；禁用、零调整、零mix和恒等节点不产生虚假的非中性/空间能力。回退按下列独立提交逆序执行。
- 实施提交：`e3a558c` UI规范状态；`2971a94` GradePlan；`8273ea9` product CI；`4a38397` 独立review修复与任务归并；`86125ce` closeout删除未调用的旧图遍历助手并更新模块说明，不改变颜色执行路径。
- AC-01：任一v0–v16合法中性状态可判定且产品测试在CI product job失败关闭；workflow成员和实际依赖结果均有失败路径测试。
- AC-02：UI构造器注入合法v0后内部为v16，revision保持。
- AC-03：GradePlan状态副本隔离；全局调整可烘焙；有效空间窗口拒绝3D LUT；禁用/中性二级、恒等图、零mix节点保持正确中性与LUT能力。
- AC-04：历史v0 LUT烘焙保持来源schema像素语义；已复现的升级差异0.05不进入历史执行路径，LUT边界误差为0。
- AC-05：精确提交tip上的全量产品测试、portable、Windows、CI守卫和diff卫生通过；隔离OBS/GPU扩展通过；`eae0068` GitHub hosted CI已通过，其后的合同/证据提交须以当前PR head重跑并在完成前保持pending；采集设备、客户安装和真实相机链路明确not_run。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview` 已推送；Draft PR #76；未创建独立Issue。
- 作者测试与原始输出：在独立干净worktree、tip `c40e6af4721b19ff65839c1fb2547f6c162eed76` 执行全量产品测试 → 618项通过、2项skip；portable通过（CI测试34项）；Windows 149项通过；`git diff --check fd928cd..c40e6af`通过。独立QA另在同一tip完成隔离OBS/GPU 65³ LUT验证。closeout提交 `86125ce` 仅更新模块说明并删除零引用的 `_graph_order`；当前作者验证tip `90673aac65f09f97c05ae0381645f552603e16c6` 上，针对 `apply/graph/v16/GradePlan` 的60项回归通过、全量产品618项通过（2项skip）、portable通过、Windows 149项通过、diff check通过。最终独立复核待办；设备、客户安装和真实相机链路未运行。
- 独立review记录/版本/结论：`P7-UI-S9-STABILITY-BUNDLE-01-independent-review.md`、`docs/engineering/evidence/P7-UI-S9-STABILITY-BUNDLE-01-review.json`；原实现候选 `c40e6af` 与closeout `27ea3b68` 均完成独立复核；最终Standards/Spec均0 findings。
- QA记录/版本/结论：`P7-UI-S9-STABILITY-BUNDLE-01-qa.md`、`docs/engineering/evidence/P7-UI-S9-STABILITY-BUNDLE-01-qa.json`；`c40e6af` 隔离OBS/GPU QA pass；`27ea3b68` closeout增量QA pass，新增缺陷0。
- 远端CI记录：Draft PR #76 首次 push/pull_request 两次 product job 均失败；Ubuntu 缺少 `libEGL.so.1` 导致25个Qt相关导入错误，Windows命名管道用例在Linux导入 `PipeConnection` 失败，聚合门禁正确失败关闭。修复为 product job 显式安装最小 `libegl1`、非Windows平台明确skip命名管道用例并由Windows job单独执行；两条workflow合同测试先红后绿。修复tip `eae0068` 的 push 与 pull_request 两套 portable、product、Windows、OBS 30/33 native、ci-gate 共12项全部通过；本地产品618项通过（2项skip）、CI合同13项通过、Windows命名管道2项通过、portable与Windows门禁通过。
- 合并/发布授权：负责人 2026-12-09 明确授权合并，PR #76 已按门禁合入 main（详见末尾「合并记录」）；不构成 OBS 运行、客户安装或发布授权。
- 未验证项与交接：`eae0068` GitHub hosted CI已通过；采集设备、客户安装、真实相机链路、4K60和HDR显示仍not_run；隔离OBS/GPU已通过，不外推为客户链路验收。

## 合并记录（2026-12-09）

- 授权：负责人 2026-12-09 在会话中明确授权把 PR #76 转正、以负责人名义发布合并授权签收并合并到 main。
- PR/合并：PR [#76](https://github.com/yxsj-tst/yx-color-workbench/pull/76) 于 2026-12-09T17:40:58Z 合并，merge commit `5b120a66b1bf664cb97db06591c7de9d3569b811`；main 由此包含 S9 分支全部 80 个提交。
- 门禁：`python -B tools/ci/merge_preflight.py --pr 76 --review-comment 7559679740 --qa-comment 7559680484 --authorization-comment 7560284159` → `eligible_for_manual_merge`；CI run `48359202344`，required jobs 全部 success。
- 历史不变：本卡 AC 与证据原文保留；`isolation_pass` 仍 false，P2/P4/P7 Gate、客户安装与发布均未因合并改变。
