# P7-UI-S9 v16 审查、QA 与 OBS 实机记录

- 记录时间：2026-12-07（America/New_York）
- 分支：`codex/p7-ui-s9-grade-preview`
- 最终提交：`8a9eda5`（QA 修复 + OBS 证据）
- 交付包：`review/runtime-private/yx-cwb-preview-cn/build55/dist`
- 桌面副本：`D:\Users\Administrator\Desktop\调色台\YX-Color-Workbench-GradePreview`
- 状态：**AI 独立代码审查通过、AI 独立 QA 18/18 通过、build55 冒烟与打包版 OBS 探测通过。缺人工 reviewer/QA 签字；未做安装包/签名。**

## 1. 范围

v5–v16 工具与节点能力：Levels、分离色调、单色、Hue 扇区、Hue 曲线、Chroma-Luma、ColorWarper、HDR 六区、节点图（单链/并行/节点 LUT/节点二级）、双 LUT/输入域、批量与 OBS LUT 推送。

## 2. 最终验证

| 检查 | 命令/对象 | 结果 |
|---|---|---|
| 产品单测 | `python -B -m unittest discover -s product/tests -p "test_*.py"` | `Ran 605 tests ... OK (skipped=2)` |
| portable 门禁 | `python -B tools/ci/run_checks.py --suite portable` | passed；`OBS_runtime_device_delivery=not_run`（门禁本身） |
| 性能 | `python -B tools/bench_grade_chain.py` | 720p apply **190.7 ms**；33³ **6.9 ms**；65³ **61.5 ms** |
| build55 冒烟 | 启动包内 exe 8 秒 | 进程存活，无崩溃 |
| build55 打包版 OBS 探测 | `YX_CWB_OBS_SELFTEST` | `status=ok`，OBS 30.0.0 / ws 5.3.3，1 个 `clut_filter` 目标，配置已恢复 |
| v16 全链 OBS UI 推送（作者，旧中心） | `tools/run_obs_lut_gpu_case.py --ui-push` | pass；max_diff 3.0、mean 0.3127、>2 像素 10；LUT sha 69ecea72，已被新证据取代 |
| v16 全链 OBS UI 推送（作者，当前中心） | 同工具，build55 行为 | pass；max_diff **3.0**、mean **0.2841**、>2 像素 7；LUT sha **20d4ac31** |
| v16 全链 OBS UI 推送（独立 QA） | 同工具，独立运行 | pass；max_diff 3.0、mean 0.2841、>2 像素 7；LUT sha 20d4ac31 |

OBS 证据：

- `docs/engineering/evidence/P7-UI-S9-v16-obs-lut-gpu-build55.json`（作者，当前中心，**有效**）
- `docs/engineering/evidence/P7-UI-S9-v16-qa18-obs.json`（独立 QA，当前中心，**有效**）
- `docs/engineering/evidence/P7-UI-S9-v16-obs-lut-gpu.json`（旧中心，已标 `superseded_by`）
- `docs/engineering/evidence/P7-UI-S9-v16-packaged-obs-probe.json`（build54 历史）
- `docs/engineering/evidence/P7-UI-S9-v16-packaged-obs-probe-build55.json`（build55，**有效**）

## 3. 代码审查（AI 独立上下文，audit-v16）

### 第一轮 `6b2c753`：不通过

3 个阻断：

1. v16 未执行 Hue 曲线（两路径 schema gate 只到 V15）。
2. 刷新/选中节点自动创建并启用节点二级，只加节点就改画面，还会产生额外 revision。
3. v15 升级用默认值重建，清空 v9–v15 字段。

主要问题：撤销/重做额外 commit、节点遮罩预览不更新、并行转换顺序、HDR 极暗差异、Hue 扇区 359° 边界、图模式重复 base primary、带窗口 LUT 烘焙不一致、峰值 nits 无效果、测试空洞。

### 第二轮 `9b267be`：仍有问题

阻断已修；剩余：极暗 HDR `0<total<=1e-9` 仍不一致、刷新后节点控件未同步、LUT 窗口拒绝过宽、测试未覆盖负/极暗与节点控件。

### 第三轮 `e267976`：通过

- 极暗 1e-4…1e-7/0 差异为 0；
- 节点控件刷新正确；
- LUT 只拒绝“启用的空间窗口”；
- 遮罩预览跟随；
- base+node 叠加语义有测试。

结论原文：**“可进入 QA，不等于可签完成。”**

第三轮后补 2 条覆盖测试（disabled graph 节点窗口、无层 spin 归零），回归 16 条、全量 605 条，提交 `c1b957b`。

### QA 后行为改动（`8a9eda5`，reviewer 聚焦复核）

- 添加节点自动启用节点图；删除最后一个节点自动禁用。
- HDR 六区中心调整为 `(-6,-4.5,-3,-1.5,-0.5,0.5)`，让 Black 覆盖 SDR 近黑。
- OBS 提示“含启用的空间窗口不能推送”；工具改用 v16 state。

复核提出两项证据/兼容性问题，已处理：

1. **HDR 中心变更会改变同一 v16 预设的渲染结果**（schema/内容哈希不变）。已在第 6 节明确；新增 pin 测试固定中心常量与 Black 参考值 `0.06129119`。这是 QA 驱动的已接受产品行为；若旧预设依赖 HDR 六区，需要重新确认画面。
2. **旧 OBS 证据对应旧中心/build54**。已用当前中心重跑，LUT sha `20d4ac31`，作者与独立 QA 结果一致（mean 0.2841、>2 像素 7）；旧 JSON 标 `superseded_by`，build55 打包探测单独记录。

## 4. QA 结果（AI 独立上下文，qa-v16）

### 第一轮：14 PASS / 3 FAIL / 18 BLOCKED

失败：

- 08：加节点后 graph 未启用，曝光无效。
- 13：sample-patches 无近黑细节，Black 看不出效果。
- 15：QA 用例选“高饱和环”，样图红块 S≈0.5–0.6，应选“中饱和环”。

修复/用例修正后复跑：

| 项 | 结果 | 证据 |
|---|---|---|
| 08 | PASS | 加节点自动 `graph.enabled=True`；中心 0.5203→0.7375；无自动节点二级；删除最后节点自动禁用 |
| 13 | PASS | 近黑阶梯图（码值 0/1/3/5/13/26）：1→0.0157（×4）、3→0.0392（×3.3）、5→0.0471（×2.4）；纯黑保持 0；峰值 nits 仍禁用 |
| 15 | PASS | 中饱和环 0° +30：红色像素平均 hue **+16.14°**；高饱和环对纯红 S=1 有效（hue +30°） |

用例说明：`sample-patches.png` 最暗为纯黑、下一档 0.223，无近黑细节，不适合验证 Black 区；13 改用近黑阶梯图。

### 最终统计：18/18 PASS

- 01–17 全部 PASS。
- 18 OBS 由 qa-v16 **独立实机**执行：OBS 30.0.0、ws 5.3.3、65³、`push_mode=ui`、max_diff 3.0、mean 0.2841、>2 像素 7；执行前 OBS 进程 0，执行后恢复 `ServerEnabled=false / AuthRequired=true`。
- QA 结论：**可以签独立 QA（有条件）**。

### QA 附带条件

1. 签字对象是最终提交与 build55；build54 不含 08/13 修复。
2. 01 的打包 exe 只验证了进程存活；图片加载/预览在源码构建验证。
3. 13 的 PASS 基于合成近黑阶梯图，已注明样图不适用。
4. 04/06/07/13/15 用像素/hue 数值量化，未做人工目视签字。

## 5. 未完成 / 不能声称

- **人工 reviewer / 人工 QA 签字**：未做；以上是 AI 子 agent 的独立上下文审查/QA。
- **客户设备安装/签名/升级回滚**：未做，且需另行授权。
- **GPU/4K60/HDR 显示端**：未验证。
- **OBS 原生插件**：没有；OBS 侧仍是内置 LUT 滤镜。
- **3D LUT 空间窗口**：无法表达；含活跃空间窗口时导出 cube/OBS 推送会报错，UI 已提示。

## 6. 已知限制

- ColorWarper、Chroma-Luma、Hue 曲线、HDR 六区是分析语义的近似实现，不是逐键对齐 JYYS。
- 节点图最多 1 个并行混合节点、2 路；不支持边权重、3 路混合。
- 图模式一级语义：base primary 全局一次，节点 primary 叠加；与 v9 初版“节点覆盖 base”不同。
- 节点二级对话框只编辑单层；窗口/mask 数值与吸管/框选/遮罩预览已联动。
- HDR 峰值 nits 为预留控件，已禁用。
- HDR 六区中心在 `8a9eda5` 从 `(-8,-6,-4,-2,-0.5,0.5)` 改为 `(-6,-4.5,-3,-1.5,-0.5,0.5)`；同一 v16 预设的 HDR 输出会变化，已用 pin 测试固定新行为。
- 近似工具标 beta；不应作为 OBS 实机通过或 JYYS 对拍依据。

## 7. 结论

- AI 代码审查第三轮通过；QA 后两处小改动已提交聚焦复核（见第 3 节）。
- AI 独立 QA 18/18 通过，OBS 18 有独立实机证据。
- build55 已重建、冒烟、打包版 OBS 探测通过，配置已恢复。
- 当前中心下的 OBS 证据（作者 + 独立 QA）LUT sha 一致，旧中心证据已标历史。
- **可进入试用/人工验收；不能签“客户交付完成”。**

下一步：

1. 人工 reviewer/QA 抽查并签字（至少 01、08、13、18）；
2. 客户安装/签名/升级回滚另行授权；
3. 不再新增调色工具，后续优先 OBS 实时链路或原生插件立项。
