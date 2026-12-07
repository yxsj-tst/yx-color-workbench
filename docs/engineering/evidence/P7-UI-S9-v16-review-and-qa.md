# P7-UI-S9 v16 审查与 QA 记录

- 记录时间：2026-12-06（America/New_York）
- 分支：`codex/p7-ui-s9-grade-preview`
- 提交：`2577689`（`feat(ui): preview the node secondary mask while its dialog is open`）
- 交付包：`review/runtime-private/yx-cwb-preview-cn/build53/dist`
- 桌面副本：`D:\Users\Administrator\Desktop\调色台\YX-Color-Workbench-GradePreview`
- 状态：**作者自测通过；独立 review 与 QA 签收未完成，按仓库流程保持待审。**

## 1. 本轮范围

v9–v16 新增与收尾：

- 节点图（输入/一级/混合/输出、单链与并行、节点级 LUT、节点级二级）
- HDR 六区 + 输出保护
- Hue 曲线（5 锚点）
- Chroma-Luma 4×4 网格
- ColorWarper（3 环 × 6 锚点）
- 节点二级对话框的吸管/框选/遮罩联动与节点遮罩预览

## 2. 自动检查（本次重跑）

| 检查 | 命令 | 结果 |
|---|---|---|
| 产品单测 | `python -B -m unittest discover -s product/tests -p "test_*.py"` | `Ran 589 tests ... OK (skipped=2)` |
| portable 门禁 | `python -B tools/ci/run_checks.py --suite portable` | `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run` |
| 性能 | `python -B tools/bench_grade_chain.py` | 720p apply **192.5 ms**；33³ bake **6.7 ms**；65³ bake **62.8 ms** |
| 打包冒烟 | 启动 `YX-Color-Workbench-GradePreview.exe`，等待 8 秒 | 进程存活，无崩溃（`PACKAGED_RUNNING`），随后主动结束 |

## 3. 未运行 / 不能声称通过

- **独立 review**：尚未由第二人审查，不能签“完成”。
- **独立 QA**：尚未按第 4 节手工用例执行并归档。
- **OBS 实机**：本提交未重连 OBS 做推送复测；`OBS_runtime_device_delivery=not_run`。历史证据只对应旧提交。
- **GPU/共享纹理、2160×3840@60、HDR 显示端**：未在本提交验证。
- **安装包/签名**：未做。

## 4. 独立 review 清单（代码与行为）

建议 reviewer 按以下点核对，不要求重跑全部功能：

1. **状态兼容**
   - `grade_state` v0–v16 升级路径均有默认值；v0 neutral 哈希历史证据不被改写。
   - 旧预设 JSON 能打开；节点 grade 只多可选键。
2. **管线顺序**
   - 一级 → 曲线 → CDL → Levels/分离/单色 → Hue 扇区 → Hue 曲线 → Chroma-Luma → ColorWarper → HDR → 二级 → LUT → 输出。
   - 节点内顺序：一级 → 曲线 → CDL → 创意 → 扇区 → 二级 → 节点 LUT → 节点 mix。
3. **纯/NumPy 等价**
   - 新增工具都有 `apply_grade_state` 与 `apply_grade_array` 等价测试（容差 1e-6）。
4. **节点图**
   - 拓扑校验拒绝多输入/多输出、环、断链、共享分支、错误端口。
   - 并行 mix 只允许 type=2、两端口、直连输出。
5. **LUT**
   - 双槽串联、槽强度、输入域映射；节点 LUT 复用对应槽数据与域；缺少数据时显式报错。
6. **二级**
   - 主链与节点层使用同一 mask/window 语义；节点对话框的目标切换不会写到主链。
7. **写 OBS 边界**
   - 只有显式连接/推送/自动推送路径写 LUT；无隐式写入。
8. **UI**
   - 15 个页签、中文文案、深色主题；节点/二级控件按选中节点类型启用。

## 5. QA 手工用例

| # | 步骤 | 预期 |
|---|---|---|
| 01 | 启动包内 exe，加载 `sample-patches.png` | 主界面出现，预览可见，无报错 |
| 02 | 右侧页签数 | 15 个：色轮/曲线/一级/CDL/风格/色相扇区/节点/HDR/Hue 曲线/Chroma-Luma/ColorWarper/输入/输出/二级/LUT |
| 03 | 风格：Levels R 入点 0.2 | 红通道暗部被压，画面偏青 |
| 04 | 分离色调：阴影 240°、强度 1 | 暗部偏蓝，高光基本不变 |
| 05 | 单色：强度 1 | 画面只剩亮度 |
| 06 | Hue 扇区：0°–20° 色相 +20 | 红色偏橙，其他色相基本不动 |
| 07 | Hue 曲线：0° 锚点 +30 | 红色整体偏橙，180° 附近不动 |
| 08 | 节点：加节点 → 曝光 +1 | 画面提亮；节点混合 0.5 时减半 |
| 09 | 并行图：切换并行、B 支路加节点、混合 0/1 | 0 偏 A 支路，1 偏 B 支路 |
| 10 | 节点 LUT：导入 cube，节点启用个人槽、强度 1 | 节点段出现 LUT look；关掉恢复 |
| 11 | 节点二级：勾选中心窗口，曝光 +0.5 | 中心变亮、边缘不变 |
| 12 | 节点二级：编辑窗口/mask → 遮罩预览 | 画布红罩对应当前节点窗口，而非主链 |
| 13 | HDR：Black EV +2 | 暗部抬起；输出保护开关能压住超白 |
| 14 | Chroma-Luma：Cb 全格 +0.05 | 画面整体偏蓝 |
| 15 | ColorWarper：高饱和环 0° 色相 +30 | 红色偏橙 |
| 16 | LUT 双通道：个人 + 风格各导入一个 cube | 两级 look 叠加，强度分别可控 |
| 17 | 批量调色 2 张，导出目录 | 生成 `*-graded.png` 和 `导出记录-*.json`，记录 count=2 |
| 18 | OBS：启用 WebSocket，连接/刷新/推送 | 需实机执行；本提交未测，不能签通过 |

## 6. 已知近似与限制

- ColorWarper、Chroma-Luma、Hue 曲线、HDR 六区是按分析语义的近似实现，不是逐键/逐像素对齐 JYYS。
- 节点二级对话框现在联动吸管、框选、遮罩预览；主链二级面板行为不变。
- 节点图不支持多于 1 个并行混合节点、3 路混合、边权重。
- 没有原生 OBS 插件；OBS 侧仍走内置 LUT 滤镜。

## 7. 结论

作者自测与 portable 门禁通过，可进入独立 review / QA。按仓库规则，**当前不能标记为完成或发布**；需要：

1. 第二人按第 4 节审查并在本文件追加结论；
2. QA 按第 5 节执行，至少覆盖 01–17，18 需 OBS 实机环境；
3. 两项都通过后，再决定交付版本与是否重打安装包。
