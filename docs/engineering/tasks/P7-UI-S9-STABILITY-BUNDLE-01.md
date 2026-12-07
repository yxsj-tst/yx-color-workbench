# P7-UI-S9-STABILITY-BUNDLE-01 状态与门禁稳定化包

状态：review

- 用户/问题与可观察目标：UI-S9 工作树存在产品测试未进入CI、UI运行时保留历史schema、能力判断分散及历史LUT语义风险；目标是在一个权威任务中恢复测试门禁并建立统一GradePlan入口。
- 权威范围：本卡归并并取代 `P7-UI-S9-CANONICAL-STATE-01`、`P7-UI-S9-GRADE-PLAN-01`、`P7-UI-S9-STABILIZE-01` 三张实施子卡的验收状态；子卡保留为历史设计/作者证据，不再作为独立任务签收。
- 范围与非目标：UI构造器升级到v16；GradePlan集中规范状态、中性、空间效果和LUT能力；产品测试进入CI及合并前策略；修复独立review发现。非目标为新增调色工具、改变已定义颜色数学、启动OBS、GPU/设备/安装验证、推送、合并或发布。
- 产品Gate/授权依据：用户连续要求继续优化并授权本地拆分提交；本任务只收紧工程与纯计算边界，不推进P2/P4/P7产品Gate。
- 风险G0/G1/G2及理由：G1；纯Python状态/离线LUT/CI配置。历史schema像素执行通过 `render_state` 保持，不接触OBS和客户状态。
- BA/设计/owner：`WorkbenchUiBridge` 拥有v16运行时状态；S2 `GradePlan` 同时拥有隔离的v16 `state` 与来源schema `render_state`，统一导出能力；workflow和merge policy共同拥有CI准入，workflow成员守卫防漏项，运行时Gate对实际依赖全部失败关闭。
- 兼容/回退：不改grade schema或冻结contracts；v0 LUT边界保持来源schema像素结果；禁用、零调整、零mix和恒等节点不产生虚假的非中性/空间能力。回退按下列独立提交逆序执行。
- 实施提交：`e3a558c` UI规范状态；`2971a94` GradePlan；`8273ea9` product CI；`4a38397` 独立review修复与任务归并。
- AC-01：任一v0–v16合法中性状态可判定且产品测试在CI product job失败关闭；workflow成员和实际依赖结果均有失败路径测试。
- AC-02：UI构造器注入合法v0后内部为v16，revision保持。
- AC-03：GradePlan状态副本隔离；全局调整可烘焙；有效空间窗口拒绝3D LUT；禁用/中性二级、恒等图、零mix节点保持正确中性与LUT能力。
- AC-04：历史v0 LUT烘焙保持来源schema像素语义；已复现的升级差异0.05不进入历史执行路径，LUT边界误差为0。
- AC-05：精确提交tip上的全量产品测试、portable、CI守卫和diff卫生通过；GitHub hosted、OBS、GPU、设备、安装明确not_run。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview`；本地提交，未推送，未创建Issue/PR。
- 作者测试与原始输出：在独立干净worktree、tip `4a38397ccfa4ba57cf8de82926e6d9654edcd56a` 执行 `python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 618 tests in 59.677s`、`OK (skipped=2)`；`python -B tools/ci/run_checks.py --suite portable` → passed，其中CI测试34项通过；`git diff --check fd928cd..HEAD`通过。当前主worktree的既有未提交 `product/yx_cwb_s2/apply.py` 未进入提交或测试tip。OBS/GPU/设备/安装均未运行。
- 独立review记录/版本/结论：pending；最终tip执行Standards/Spec双轴复核。
- QA记录/版本/结论：pending。
- 合并/发布授权：pending；不授权推送、合并、发布或安装。
- 未验证项与交接：GitHub hosted product job、OBS、GPU、设备、安装、真实相机链路均not_run。
