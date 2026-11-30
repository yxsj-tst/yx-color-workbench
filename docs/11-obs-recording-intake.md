# OBS 录像素材接收与适用边界

状态：已只读盘点 `C:\Users\Administrator\Videos` 的 7 段 OBS 录像，并在 Git 忽略的私有目录生成三帧联系表。没有修改原录像，没有启动 OBS，也没有把人物画面加入待提交文件。

## 当前结论

可作为外观参考的有四段：

- `C8782.mkv`：1080×1920、60p、约 5 分钟，多人舞台长序列与多种服装，适合观察跨人物肤色一致性、运动、黑白和彩色服装及 LED 背景。
- `2026-10-01-11-48-49.mp4`：1080×1920、60p，以白色服装和强蓝色舞台灯为主，适合观察白衣层次、冷光肤色、灯束高光和暗背景。
- `2026-10-12 05-04-47.mp4`：2160×3840、60p，多人舞台及高饱和 LED 场景，适合观察整体肤色、服装、蓝紫背景、亮点和舞台层次。
- `2026-11-15-00-06-00.mp4`：1080×1920、约 60p，单人正面、深色背景、浅色服装，适合观察面部、黑发、白衣和暗部层次。

另外两段是 Rec.709 灰阶范围图，一段是 OBS 无画面占位；它们不进入人物外观审定。

## 为什么不能直接用于 HLG hard/soft 选型

7 段文件的容器/码流标签均为：

- 8-bit `yuv420p`
- limited range
- matrix `bt709`
- transfer `bt709`
- primaries `bt709`

OBS profile 同时明确配置为 `NV12 / 709 / Partial`。因此这些文件是 OBS 输出后的 SDR Rec.709，不保留可证明的原始 HLG BT.2020 code values。即使拍摄时相机使用过 HLG，也不能把已经过 OBS 转换、滤镜或编码的录像重新当作 HLG 输入，否则会发生错误的二次 EOTF/tone mapping。

它们在项目中的正确用途是：

1. 建立覆盖不同人物、服装、灯光和背景的 SDR 现场场景压力集。
2. 检查中性起点、现场调整余量、肤色稳定性、白衣、黑发、暗部、LED 和高饱和背景伪影。
3. 未来 HLG hard/soft 输出完成后，用同类场景比较连续性、细节和可调性，而不是复刻预录人物风格。

它们不能证明：

- HLG→SDR tone curve 正确。
- BT.2020→BT.709 色域映射正确。
- Magewell 输入端保留了 HDR、10-bit 或 HDMI metadata。
- 相机 HDMI 与 OBS 录像画面完全一致。

## 后续需要的原始 HLG 样本

为了真正审定 `gamut-hard/v0` 与 `gamut-soft-a5/v0`，需要单独录一组未经未知 SDR 转换的 HLG 样本，并记录：

- 相机型号、固件、PP/HLG 模式、色域、白平衡和曝光。
- HDMI 输出分辨率、帧率、bit depth、range 和 InfoFrame。
- Magewell 模式、USB 路径以及通过 OBS 还是 SDK 取帧。
- 原始帧格式和所有转换发生的位置。

在取得该样本前，现有录像只能作为现场场景压力样本，不能关闭 P2 的 HLG 外观 Gate。

## 证据命令

```powershell
ffprobe -v error -show_entries "format=duration,size:stream=codec_name,width,height,avg_frame_rate,pix_fmt,color_range,color_space,color_transfer,color_primaries" -of json <录像文件>
```

结构化盘点见 [obs-recording-inventory.json](../review/obs-recording-inventory.json)。

