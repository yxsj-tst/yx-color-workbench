# P2 Hard/Soft 色域候选外观审定协议

状态：审定工具与合成材料已就绪；用户自述为本人 OBS 录像的 SDR 人物/舞台参考已私有导入并建立现场场景验证板，但原始 HLG 输入仍缺失，因此目前不能选定 HLG hard/soft 的最终默认策略。该选择只决定技术基线，不规定现场人物效果。

## 审定目标

在完全相同的 HLG EOTF、Method B 项目 tone curve、BT.1886 和输出条件下，只比较：

- `gamut-hard/v0`
- `gamut-soft-a5/v0`

审定要回答的是“哪种策略提供更稳定的 OBS 技术基线和现场调整余量”，不是判断哪个方案更接近某个第三方产品或预录人物效果。合成图用于暴露数学边界、断层和色相变化；人物/舞台场景用于检查可调性、细节与伪影，最终肤色和整体观感由现场决定。

## 已生成的原创合成套件

执行：

```powershell
python -B tools/generate_gamut_review_assets.py
python -B tools/verify_appearance_review_assets.py
```

生成目录：`review/generated/synthetic-v0/`。

套件包含三类 960×540 A/B 图：

1. `hue-value`：高饱和色相 × HLG signal value，用于观察高光边界、色相拐折和截顶形状。
2. `hue-saturation`：色相 × 饱和度，用于观察软压缩起点、连续性和不同色相的压缩差异。
3. `patches`：灰轴、类肤色色块、红橙黄绿青蓝紫及中性 super-white，用于快速定位差异。

这些图由项目代码生成，不含第三方图片、人物或专有测试素材。PNG 保存的是 8-bit full-range RGB 中的 inverse-BT.1886 signal；普通 PNG 查看器、系统色彩管理和显示器状态不受本工具控制，因此只能做相对 A/B，不是平台最终画面证据。

彩色 HLG 合成输入**仍**限制在 `[0,1]`（另保留中性 `1.1` super-white），以便现有 A/B 套件与历史盲测 key 可对照。项目已另立合成 CPU 契约 `color-superwhite/v0`（见 `tools/verify_color_superwhite.py`）：彩色 `HLG>1` 在 tone map 后沿 mapped-Y 中性轴去饱和或收成白，并拒绝非法 HLG；该策略**不是** ITU 规范、**不**等于本协议的外观批准，也**未**自动放宽本节输入域或关闭 hard/soft 外观 Gate。

## 盲测规则

- A/B 映射写在 `blind-key.json`，评分完成前不打开。
- 同一审定轮次所有素材使用同一 A/B 映射。
- 文件名、截图和讨论中只使用 Candidate A/B，不描述算法名称。
- 先独立评分，再集中讨论；讨论后如修改评分，保留修改原因。
- 不允许依据“更艳”“差异更大”直接判断胜负；必须说明人物、色相、层次或伪影证据。

## 授权素材 Gate

[素材清单](../review/material-manifest.json)预留四类 AUTH 槽位：

1. 面部近景：妆容、肤色高光、头发阴影。
2. 全身多人：不同肤色、服装和舞台灯光。
3. LED/高饱和：红橙、黄绿、蓝紫和渐变背景。
4. 暗场：黑色服装、阴影细节、噪点和镜面高光。

每个文件必须记录所有者、授权范围、保留规则、相机、PP/色彩模式、白平衡、曝光、HDMI 模式、采集路径和帧格式。以下内容不能进入最终审定：

- 未确认授权的人脸或客户直播间截图。
- 微信/群聊压缩图、屏幕拍摄或无法确认处理链的图片。
- 只有相机 JPEG、没有 HDMI/采集路径信息的文件。
- 已经经过未知 LUT、美颜、直播伴侣二次处理的文件。

## 建议查看条件

- 优先使用已标定的 Rec.709、D65、gamma 2.4、约 100 cd/m² 显示条件。
- 关闭夜间模式、HDR 桌面、显卡动态对比度和显示器鲜艳增强。
- 记录显示器、显示模式、环境光和查看软件；无法标定时标记为“非受控预审”。
- 同时查看适应窗口大小和 100% 像素；不要只看缩略图。
- 至少一名实际负责现场调色的人评分；建议两人独立评分。只有一人时结论标记为“初审”。

## 评分和淘汰

使用 [appearance-review-template.csv](../review/appearance-review-template.csv)，分别记录：

- 肤色自然度
- 色相稳定性
- 高光过渡
- 渐变连续性
- 细节保持
- LED 高饱和颜色表现
- 总体偏好和伪影说明

任何候选出现稳定可复现的 hue flip、明显分界线、大片细节坍塌、非有限值或输出越界，均记为 critical artifact，不能成为默认方案。分数只辅助整理，最终结论必须包含具体素材位置和可复现描述。

## 决策出口

完成 AUTH-001 至 AUTH-004 后，由负责人签出以下之一：

- `approved_default`：批准为首版默认策略。
- `approved_fallback`：保留为诊断或特殊素材备选。
- `needs_revision`：明确问题和下一轮只允许改变的变量。
- `rejected`：记录淘汰证据，保留 reference 以防重复试错。

在负责人签出前，P2 只能记录“数值候选通过、外观未审定”，不得进入 GPU 默认实现。

## 当前输出原文

```text
synthetic_review_charts: charts=3, candidates=2, png_files=6
output_dimensions=960x540
review_status=relative_synthetic_only_not_final_appearance_approval
```

