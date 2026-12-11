# P7-UI-S11-GRADE-PLAN-PIPELINE-01 渲染计划语义集中化

状态：review（作者实现与验证完成；独立 review/QA 待办）

- 用户/问题：`grade_state` 的版本与阶段判断散落在 CPU 预览渲染实现中，后续原生 GPU Adapter 若重复这些判断，容易出现 CPU、GPU、OBS 处理顺序或旧版本语义不一致。用户已明确允许在必要时修改 `grade_state` 与四份冻结契约。
- 可观察目标：所有渲染 Adapter 都能通过一个小型 `GradePlan` Interface 获得有序阶段与源版本兼容语义；CPU 预览不再直接枚举 `grade_state.v1`–`v16`，且现有像素结果保持不变。
- 范围：深化 `yx_cwb_s2.grade_plan`；让 NumPy CPU 渲染 Adapter 消费编译后的计划；补充计划和像素兼容回归。
- 非目标：本切片不实现 D3D11/OBS Adapter，不启动 OBS/GPU/设备，不修改颜色数学，不新增产品参数。若实现证明现有序列化字段足够，则不为了版本号而新增 `grade_state.v17`，也不改四份领域契约。
- 风险：G1。纯计算结构调整；若像素兼容测试发现旧 Schema 语义无法无损表达，再单独升级为 G2 契约任务。
- 设计/状态 owner：`compile_grade_plan` 是版本兼容与阶段顺序的唯一 seam；`GradePlan` 提供不可变的有序阶段 Interface。渲染 Adapter 只消费计划，不自行判断 Schema 版本。
- 兼容/回退：`apply_grade_array` 继续接受现有字典，也新增接受已编译计划；公共 `grade_state`、content hash、迁移结果和 OBS 写入协议保持不变。回退可恢复 CPU Adapter 的旧 Schema 分支，序列化数据不需要回滚。

## 验收条件

- AC-01：`GradePlan` 暴露稳定、有序、不可变的阶段列表；旧 Schema 只包含其历史上实际执行的阶段。
- AC-02：CPU 渲染 Adapter 不再枚举 Schema 常量，所有版本兼容判断集中在 `grade_plan`。
- AC-03：`apply_grade_array` 同时接受原始状态和已编译计划；已编译计划路径不重复校验/编译。
- AC-04：v0–v16 代表性状态、图、LUT、二级调色和当前完整 product 回归保持通过。
- AC-05：portable suite 与 `git diff --check` 通过；OBS/GPU/设备/安装为 not_applicable。

## 证据与签收

- 作者验证：`python -B -m unittest product.tests.test_grade_plan product.tests.test_grade_render product.tests.test_grade_lut` → 31 项通过；`python -B -m unittest discover -s product/tests -p 'test_*.py'` → 632 项通过、2 项 skip；`python -B tools/ci/run_checks.py --suite portable` → passed；`git diff --check` → passed。
- 契约结论：用户已授权必要时修改 `grade_state` 与四份冻结契约；本实现走查确认现有字段足以无损表达 v1–v16。v0 启用的历史占位 LUT 无法无损升级，因此计划明确保留 `placeholder` 语义和源状态，没有伪造 v17 或修改契约。
- 独立 review：pending
- QA：pending
- 合并/发布/安装：未授权
