# P7-UI-S9-GRADE-PLAN-01 统一调色计划计算入口

状态：superseded（验收归并至 `P7-UI-S9-STABILITY-BUNDLE-01`）

> 本卡保留历史设计与作者证据，不再作为独立任务签收。

- 用户/问题与可观察目标：预览中性判断与LUT导出的空间能力判断分散在UI模块，且各自处理历史schema；目标是用一个纯计算入口生成v16规范状态和能力结论。
- 范围与非目标：新增 `compile_grade_plan(raw_state) -> GradePlan`，集中 `is_neutral`、`has_spatial_effects`、`can_bake_3d_lut`，让中性检查、LUT烘焙、误差测量和缓存键复用。非目标为改变颜色数学、grade schema、OBS/GPU路径或产品交互。
- 产品Gate/授权依据：用户要求继续下一步优化；本任务是既定GradePlan垂直切片。
- 风险G0/G1/G2及理由：G1；纯Python状态计算和离线LUT路径，不触碰OBS、设备、安装或客户状态。
- BA/交互/接口设计与异常、状态owner：S2拥有状态规范化和能力计算；`GradePlan.state`返回隔离的v16状态，`GradePlan.render_state`返回隔离的已验证来源schema状态，调用者不能回写计划；非法或不可迁移状态沿用既有校验/升级异常。
- 冻结契约/兼容/数据/回退影响：不改grade schema；历史合法状态升级为v16计算能力，但LUT像素执行、误差测量和缓存键使用来源schema状态，避免升级新增的中性阶段改变历史像素语义。
- AC-01：v0中性状态编译为v16，保留revision，判定中性、无空间效果且可烘焙3D LUT。
- AC-02：全局非中性调整仍可烘焙；主二级或已启用图节点中的活动窗口判定为空间效果并拒绝3D LUT；中性窗口仍可烘焙。
- AC-03：计划不受原始输入或调用者取得的状态副本后续修改影响；禁用或调整量中性的二级层保持像素中性；历史schema LUT烘焙保持历史像素语义。
- AC-04：GradePlan、LUT、render、v16回归、全量产品和portable测试通过；不启动OBS。
- 依赖与待拍板项：本任务只统一当前三个能力字段；后续渲染资源解析、GPU计划或缓存生命周期另立任务。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview`；未创建Issue/PR，未授权推送。
- 作者测试与原始输出：初始TDD红灯 `python -B -m unittest product.tests.test_grade_plan -v` → 缺少 `yx_cwb_s2.grade_plan`；review修复测试先复现四依赖CI Gate失败、禁用/中性二级误判和v0 LUT蓝通道0.05偏差。最终针对性 GradePlan/LUT/render/v16 回归39项通过；全量 `python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 616 tests in 59.852s`、`OK (skipped=2)`；`python -B tools/ci/run_checks.py --suite portable` → passed，CI测试33项通过。OBS/GPU/设备/安装均未运行。
- 独立review记录/版本/结论：由权威归并任务统一复核。
- QA记录/版本/结论：已归并至 `P7-UI-S9-STABILITY-BUNDLE-01`；本历史子卡不再单独签收。
- 合并/发布授权：pending；不授权合并、发布或安装。
- 未验证项与交接：OBS、GPU、设备、安装均not_run。
