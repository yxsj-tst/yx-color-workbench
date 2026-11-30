# SDR 现场场景验证板 v0

状态：10 个代表帧已经固定并生成本机私有看板；它们用于检验中性起点、现场调整余量和伪影风险，不是首版统一人物目标，也不要求所有直播间匹配这些肤色或风格。

## 产品决定

人物画面必须由调试老师结合现场决定，包括相机与 Picture Profile、曝光与白平衡、采集链、灯光、妆造、人物肤色、LED 背景和客户对冷暖风格的偏好。

软件负责提供：

- 不预设固定人物风格的中性起点。
- 可预测且足够的冷暖、明暗、饱和度和局部调整余量。
- 白衣、黑发、暗部、灯束与高饱和 LED 的细节保护。
- 调整前后可比较、可撤销、可保存到具体场次与机位。
- 不同输入路径和现场条件下显式的限制与人工确认出口。

正式领域词汇见 [GLOSSARY.md](../GLOSSARY.md)，决定依据见 [ADR-0001](adr/0001-person-appearance-is-decided-on-site.md)。

## 场景板组成

从三段干净的 OBS Rec.709 录像中固定：

- `FACE-01`：1 个单人正面帧，覆盖面部、黑发、白衣和暗背景。
- `MIXED-01` 至 `MIXED-05`：5 个多人舞台帧，覆盖不同人物、黑白及彩色服装、粉色地面元素、蓝紫 LED 和运动阶段。
- `COOL-01` 至 `COOL-04`：4 个强冷蓝灯光帧，覆盖白衣层次、冷光人物、灯束高光、队形纵深和暗部。

原先候选的 `2026-10-12 05-04-47.mp4` 包含分屏、色彩图和局部放大，是技术测试合成，不适合作为干净现场场景，已从本板移除但仍保留在 OBS 技术参考清单中。

## 隐私与文件位置

代表帧和 HTML 查看器生成在：

```text
review/intake/private/sdr-field-scenario-board-v0/
```

该目录由 `.gitignore` 排除，不进入提交。仓库只保存来源文件名、时间点、覆盖用途和空白评估表：

- [固定场景清单](../review/sdr-field-scenario-manifest.json)
- [现场可调性评估表](../review/sdr-field-evaluation-template.csv)

## 每个场景要验证什么

评估的不是“这张人物够不够漂亮”，而是：

1. 初始状态是否中性、稳定，没有无依据的固定肤色偏置。
2. 调试老师能否把肤色向冷白或暖调调整，同时避免背景和服装失控。
3. 白衣网眼、褶皱和边缘是否有余量，调整后不会迅速变成一片白。
4. 黑发、黑衣和暗舞台是否能分层，抬暗部时不会整体发灰。
5. 蓝色灯束和蓝紫背景是否连续，不出现 hue flip、硬边或局部色块。
6. 粉色地面、黄色服装、人物和白衣能否保持分离。
7. 顶部灯具、镜面反射和人物高光是否有足够 roll-off 控制余量。
8. 运动帧是否保留服装纹理、头发边缘和人物层次。

录像可能已经包含美颜、滤镜、灯光塑形或其它未知处理，因此只作为现场复杂度样本，不能作为色彩还原真值、相机 reference 或固定效果模板。

## 评估步骤

1. 打开私有 `index.html`，在同一显示条件下顺序查看 10 帧。
2. 在 `sdr-field-evaluation-template.csv` 中将 `keep_as_field_scenario` 填为 `yes`、`no` 或 `conditional`。
3. 记录当前中性起点的问题、所需现场控制、可接受调整范围和不可接受伪影。
4. 至少保留一个单人、两个普通舞台和两个强冷光场景，形成首版最小压力集。
5. 后续每个 HLG、S-Log 或 Rec.709 输入候选都用同一压力集检查，但最终人物观感仍由现场调试老师确认并写入调试档案。

## 生成与验证

```powershell
python -B tools/generate_sdr_field_scenario_board.py
python -B tools/verify_sdr_field_scenario_board.py
```

期望输出：

```text
sdr_field_scenario_board: frames=10, sources=3
board_status=private_generated_field_evaluation_pending
sdr_field_scenario_assets: frames=10, sources=3, hashes=passed
review_template: rows=10, initial_status=pending
privacy_check: derived_frames_and_viewer_under_gitignored_path=true
board_gate=ready_for_field_adjustability_review
```
