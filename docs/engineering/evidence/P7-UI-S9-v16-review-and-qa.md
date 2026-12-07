# P7-UI-S9 v16 审查与 QA 记录

- 记录时间：2026-12-06（America/New_York），第二轮修复后更新
- 分支：`codex/p7-ui-s9-grade-preview`
- 代码提交：`c1b957b`（修复与回归测试）；文档提交在本次更新后追加
- 交付包：`review/runtime-private/yx-cwb-preview-cn/build54/dist`
- 桌面副本：`D:\Users\Administrator\Desktop\调色台\YX-Color-Workbench-GradePreview`
- 状态：**代码审查（AI 独立上下文）在第三轮通过；独立 QA 与 OBS 实机未完成，不能签完成。**

## 1. 范围

v5–v16 工具与 v9–v16 节点/图能力：Levels、分离色调、单色、Hue 扇区、Hue 曲线、Chroma-Luma、ColorWarper、HDR 六区、节点图（单链/并行/节点 LUT/节点二级）、双 LUT/输入域。

## 2. 本轮自动检查

| 检查 | 命令 | 结果 |
|---|---|---|
| 产品单测 | `python -B -m unittest discover -s product/tests -p "test_*.py"` | `Ran 605 tests ... OK (skipped=2)` |
| portable 门禁 | `python -B tools/ci/run_checks.py --suite portable` | `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run` |
| 性能 | `python -B tools/bench_grade_chain.py` | 720p apply **190.7 ms**；33³ bake **6.9 ms**；65³ bake **61.5 ms** |
| 打包冒烟 | 启动 build54 exe，等待 8 秒 | `PACKAGED_RUNNING`，无崩溃，随后主动结束 |

## 3. 独立审查历史

审查者：`audit-v16` 子 agent（独立上下文，非人工）。只读审查，不改文件、不提交。

### 第一轮（对象 `6b2c753`）：不通过

阻断问题：

1. **v16 未执行 Hue 曲线**：`apply.py` 与 `grade_render.py` 的 schema gate 只到 V15。
2. **刷新/选中节点自动创建并启用节点二级**：UI 控件在 `apply_model` 期间回写 state；默认层 `enabled=True`、+0.3 EV，导致只加节点就改画面；刷新还会产生额外 revision，可能触发自动推送。
3. **v15 升级丢字段**：升级用默认值重建，清空 v9–v15 的 secondaries/levels/hue_sectors/style_lut/HDR/hue_curve/chroma_luma/graph。

主要问题：撤销/重做额外 commit、节点遮罩预览不更新、并行转换顺序、HDR 负/极暗差异、Hue 扇区 359° 边界、图模式重复 base primary、带窗口烘焙 3D LUT 不一致、HDR 峰值 nits 无效果、测试覆盖空洞。

修复提交：`9b267be`。

### 第二轮（对象 `9b267be`）：仍有问题

- B1/B2/B3 已确认修复；M2/M3/M5/M6 原问题已修复。
- 剩余：极暗 HDR（`0 < total <= 1e-9`）仍不一致；节点控件刷新后未同步（`_on_graph_node_selected` 在 `_syncing` 时提前返回）；LUT 窗口拒绝过宽（未检查 graph/node 启用与 adjust 中性）；M4 负像素测试实际被输入截断，未覆盖；B3 测试字段不完整。
- M6 语义变为“base primary 全局一次 + 节点叠加”，需明确并测试。

修复提交：`e267976`。

### 第三轮（对象 `e267976`）：通过

复核点全部通过：

- 极暗 HDR：1e-4/1e-5/1e-6/1e-7/0 的 pure/NumPy diff 均为 0。
- 节点控件刷新：exposure 0.7、contrast 1.3、sat 0.5、mix 0.7 正确显示；无层时 spin 被拒绝并回到 0；勾选后 UI 与 state 一致。
- LUT：graph/node 未启用或 adjust 中性时允许烘焙；启用的节点窗口拒绝。
- 节点遮罩预览：`_apply_node_secondary_layer` 后 preview layer 跟随。
- M6 叠加语义有测试（base+1EV、node+1EV → 0.8）。
- `test_s2_v16_regressions.py` 14 条通过，全量 603 条通过。

结论原文：**“可进入 QA，不等于可签完成。”**

复核后补了 2 条覆盖测试（disabled graph + 节点窗口允许烘焙、无层 spin 归零），当前回归 16 条、全量 605 条，提交 `c1b957b`。

## 4. 已修复项清单

| 编号 | 问题 | 修复 |
|---|---|---|
| B1 | v16 Hue 曲线不执行 | 两路径 gate 补 V16 |
| B2 | 刷新/选中自动建节点二级 | 默认层 disabled、调整需已有层、信号 `_syncing` 守卫、嵌套标志恢复 |
| B3 | v15 升级丢字段 | 升级改为 `setdefault` 保留已有字段 |
| M1 | 撤销/重做额外 commit | 控件信号守卫 + 嵌套 `_syncing` 保存恢复 |
| M2 | 节点遮罩预览快照不更新 | 每次 layer 回写同时更新 preview |
| M3 | 并行转换顺序 | 按 edges 从输入到输出重建 A 链 |
| M4 | HDR 极暗差异 | 两路径统一 `total > 0` 回退，容差 1e-12 测试 |
| M5 | Hue 扇区 359° 邻区 | 按实际角距选择相邻扇区 |
| M6 | 图模式重复 base primary | base 一次 + 节点叠加，写入测试 |
| M7 | 带窗口 LUT 烘焙不一致 | 活跃空间窗口拒绝 3D LUT 烘焙；中性/未启用允许 |
| M8 | 峰值 nits 无效果 | UI 禁用并标注“预留参数” |
| — | 对比导出漏 style LUT | 补参数，手工验证导出成功 |

## 5. 未运行 / 不能声称通过

- **独立 QA**：尚未按第 6 节手工执行并归档；作者只做了自动测试与冒烟。
- **OBS 实机**：build54 未重连 OBS 做推送/自动推送复测；`OBS_runtime_device_delivery=not_run`。
- **GPU/4K60/HDR 显示端**：未验证。
- **安装包/签名**：未做。
- **人工审查**：审查者为 AI 子 agent，不是人类 reviewer；仓库若要求人工签字，仍缺。

## 6. QA 手工用例（待执行）

| # | 步骤 | 预期 |
|---|---|---|
| 01 | 启动 build54，加载 `sample-patches.png` | 主界面、预览正常 |
| 02 | 页签数量 | 15 个，顺序见试用说明 |
| 03 | Levels R 入点 0.2 | 红通道暗部压缩 |
| 04 | 分离色调阴影 240° 强度 1 | 暗部偏蓝 |
| 05 | 单色强度 1 | 只剩亮度 |
| 06 | Hue 扇区 0°–20° 色相 +20 | 红色偏橙 |
| 07 | Hue 曲线 0° 锚点 +30 | 红色偏橙（v16 已修复） |
| 08 | 添加节点、曝光 +1 | 画面提亮；不应自动出现节点二级窗口 |
| 09 | 并行图、B 支路加节点、混合 0/1 | 两路切换 |
| 10 | 节点 LUT：导入 cube、启用个人槽 | 节点段出现 look |
| 11 | 节点二级：勾选中心窗口、曝光 +0.5 | 中心变亮，边缘不变 |
| 12 | 节点二级：编辑窗口/mask、开遮罩预览、拖动窗口 | 红罩跟随当前节点窗口 |
| 13 | HDR：Black EV +2 | 暗部抬起；峰值 nits 控件应为禁用 |
| 14 | Chroma-Luma：Cb 全格 +0.05 | 整体偏蓝 |
| 15 | ColorWarper：高饱和环 0° +30 | 红色偏橙 |
| 16 | LUT 双通道各导入一个 cube | 两级 look 叠加 |
| 17 | 批量 2 张 | 生成 `*-graded.png` 与 `导出记录-*.json` |
| 18 | OBS 连接/刷新/推送 | 需实机；本版本未测，不能签通过 |

## 7. 已知限制

- ColorWarper、Chroma-Luma、Hue 曲线、HDR 六区是分析语义的近似实现，不是逐键对齐 JYYS。
- 节点图最多 1 个并行混合节点、2 路混合；不支持边权重、3 路混合。
- 图模式一级语义：**base primary 全局应用一次，节点 primary 在此基础上叠加**；与 v9 初版“节点覆盖 base”不同，v9–v15 旧预设若同时设置 base 与节点曝光，画面会变化。已作为明确语义写入测试，需 QA 确认可接受。
- 节点二级对话框已隐藏多层按钮，只编辑单层；窗口/mask 数值已联动。
- 含活跃空间窗口时禁止烘焙 3D LUT（导出 cube / OBS 推送会报错），因为 3D LUT 无法表达空间窗口。
- 没有原生 OBS 插件，OBS 侧仍走内置 LUT 滤镜。

## 8. 结论

代码审查在第三轮通过，自动测试 605 项全绿，portable 通过，build54 冒烟正常。**当前仍不能签完成或发布**，需要：

1. 人工或独立 QA 按第 6 节执行 01–17，并记录结果；
2. 在装有 OBS 的机器上执行 18；
3. QA 通过后更新本记录，再决定是否交付与重打包。
