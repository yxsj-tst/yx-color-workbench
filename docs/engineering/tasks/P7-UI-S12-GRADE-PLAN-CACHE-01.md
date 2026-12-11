# P7-UI-S12-GRADE-PLAN-CACHE-01 UI 复用已编译调色计划

状态：review（作者实现与验证完成；独立 review/QA 待办）

- 用户/问题：S11 已让 CPU 渲染接受 `GradePlan`，但 UI 仍在每次预览重绘、批量导出和 LUT 烘焙时传入原始字典，重复执行完整 Schema 校验与计划编译。
- 可观察目标：调色状态每次真正变化只编译一次；预览重绘、分屏、导出、批处理和 OBS LUT 烘焙复用同一不可变计划。
- 范围：`GradeImagePreview` 的计划所有权，以及 `grade_render`/`grade_lut` 对已编译计划的复用。
- 非目标：不改颜色数学、`grade_state` 或四份契约；不实现 GPU Adapter；不启动 OBS/GPU/设备或安装。
- 风险：G1。UI 进程内缓存；计划仍包含自身隔离副本，状态变化由 `set_grade_state` 失效并重编译。
- 设计/状态 owner：`GradeImagePreview.set_grade_state` 是 UI 计划生命周期的 seam。它先编译成功再替换当前状态与计划；相同状态不重复编译。
- 兼容/回退：公开字典输入保持兼容；渲染/LUT 函数额外接受 `GradePlan`。回退只需恢复各调用点传字典，无序列化迁移。

## 验收条件

- AC-01：一次状态更新只编译一次；重复设置相同状态以及同状态多次重绘不重编译。
- AC-02：预览、全分辨率导出、批处理与 LUT 烘焙均消费缓存计划，像素结果不变。
- AC-03：无效状态在替换当前有效状态之前失败，不能留下状态/计划不一致。
- AC-04：针对性 UI/LUT 测试、完整 product 测试、portable suite 与 `git diff --check` 通过。

## 依赖与签收

- 依赖：S11 提交 `a92dfb523be87373a4f9ccc327702f692a6c12a6`；本分支为堆叠分支，S11 未合并前不得单独合并。
- 作者验证：`python -B -m unittest product.tests.test_grade_plan product.tests.test_grade_render product.tests.test_grade_lut product.tests.test_ui_grade_preview` → 79 项通过；`python -B -m unittest discover -s product/tests -p 'test_*.py'` → 636 项通过、2 项 skip；`python -B tools/ci/run_checks.py --suite portable` → passed；`git diff --check` → passed。
- 独立 review：pending
- QA：pending
- 合并/发布/安装：未授权
