# P4 GPU 恒等纹理渲染与像素读回基线

日期：2026-11-30。首次完成自定义 GPU 像素路径的双端基础验证。范围为独立 libobs D3D11 context 的纹理 → 原创 effect → render target → staging surface → CPU 比较，不是完整 OBS 源/滤镜链或实时预览。P4 整体未通过。

## 验收标准先于运行

标准记录在 [GPU identity profile](../tests/reference/gpu-identity-profile.v0.json)：

- RGBA8/BGRA8 原码路径：RGB 和 alpha 误差均为 0。
- sRGB 纹理视图解码 + sRGB framebuffer 编码：RGB 最多 1 个 8-bit 码值，alpha 为 0。
- RGBA16F 原码路径：与已量化的 half 输入比较，数值误差为 0，不用 CPU double reference 的 1e-12 阈值替代 GPU 判据。
- 故意错配 sRGB 的负对照必须不能通过恒等判据，且 RGB 最大偏差至少 8，alpha 仍须不变。

本轮新增两像素几何回归，没有改动这些误差限。最终正例实际都达到 0，未用允许的 1 个码值掩盖版本差异。

## 原创实验实现

`gpu_identity.effect` 只做点采样和四通道传递，使用公开 ViewProj 变换，不加入矩阵调色、曝光、曲线、LUT、锐化或美颜。渲染时关闭 blending/depth/cull，不做 alpha 预乘或去预乘；alpha=0 的非零 RGB 也应原样保留。每趟重新提交纹理和图形变换，没有按参数不变跳过上传的优化。

`gpu_identity_probe.cpp` 用 OBS 30 公共头文件构建同一原生程序，动态加载两个私有发行目录各自的 obs.dll 与 libobs-d3d11.dll。不调用 obs64.exe，不加载/保存 OBS 场景，不安装插件。每个测试子进程创建独立图形 context。

CPU 输入由固定合成图案生成：RGB 码值扫描、独立通道、0/部分/全 alpha、奇数尺寸、half 扩展值 -2..4。输出按真实 staging row pitch 逐行打包，不把 pitch 假定为 width×bpp。checker 独立从保留的输入/输出 bytes 重算误差和摘要。图形 API 依据：[Core Graphics API](https://docs.obsproject.com/reference-libobs-graphics-graphics)、[Rendering Graphics](https://docs.obsproject.com/graphics)。

## 发现并修正的原型兼容错误

首轮 gpu1 中，OBS 30 的正例通过，33.0.3 首个原码用例出现错误。缩小到两个不透明像素后，同一输入得到：

```text
OBS 30: [20,30,40,255, 220,230,240,255]  identity=true
OBS 33: [220,230,240,255, 0,0,0,0]       identity=false
```

排查时先列出三个可证伪方向：绘制助手几何坐标约定、viewport/projection 状态、宽高 uniform 传递。公开 33.0.3 图形实现表明 sprite 使用单位几何并通过图形矩阵缩放；本机 SDK 30 对应实现直接生成尺寸相关几何。原型错误地直接用顶点坐标除以宽高、绕过公开变换，导致 33 上缩成一个像素。这是原型假设错误，不能据此判断 OBS 33 画质错误。[33.0.3 图形实现](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/graphics/graphics.c)。

修正为使用公开 ViewProj 和正交投影，保持像素采样逻辑及阈值不变。最小回归两端逐字节一致，然后重跑完整集合。没有复制第三方 shader 或图形函数实现，仅按公开接口和矩阵数学编写原型。

诊断采用 diagnosing-bugs 的最小失败回路；工具保留在明确标记的 `tools/debug/diagnose_gpu_geometry.py`。旧失败程序与 shader 分别保留为私有 `gpu-identity-probe-before-geometry.exe`、`gpu-identity-before-geometry.effect`，不覆盖失败证据。

## 最终双端结果

使用 OBS 30.0.0 与 33.0.3 原生图形运行库各执行 13 个正例、2 个负对照。硬件记录为本机 NVIDIA GeForce RTX 5060 Ti、Direct3D 11；不据此推导其他设备或驱动表现。

| 验证组 | 覆盖 | 结果 |
|---|---|---|
| 两像素回归 | 2×1，RGBA8 | 两端逐字节一致 |
| 8-bit 码值 | RGBA8/BGRA8，RGB 0..255 | 原码和 sRGB 往返均实测零误差 |
| alpha/行距 | 17×9，透明及部分 alpha | 四通道保持，使用实际 pitch |
| half 扩展值 | RGBA16F，负值及 >1，alpha 0/.25/.5/1 | 数值零误差，无意外裁切 |
| 两趟 | RGBA8 与 RGBA16F | 零误差 |
| 交替纹理 | A/B/A，三个读回 | 未滞留旧纹理 |
| 4K 单帧 | RGBA8 原码、BGRA8 sRGB 往返 | 零误差 |
| 错配负对照 | 只解码不编码、只编码不解码 | 均被恒等 checker 拒绝，最大 RGB 偏差 73，alpha 不变 |

最终完整证据名为 gpu2；每端 13/13 正例、2/2 反例识别通过。所有正例 RGB 最大误差 0、alpha 误差 0。不是把两个负对照报告成“零误差通过”。

## 构建、命令与输出

同一 EXE 在两个发行目录运行，SHA256：

`8eb4079e41c199f55c498f45cec61e79aab9e986767d16b2a82a482e52abebfe`

原生程序已构建并在两端运行；未修改或部署前轮前端探针 DLL。所有运行证据、输入、输出、库摘要和原生日志均在私有忽略目录 `review/runtime-private/gpu-identity-{30,33}-gpu2/`。

最终进程查询 gpu2-final-processes.json 记录 OBS 数量为 0。git diff --check 无输出；当前文件未跟踪，该命令不覆盖未跟踪文件，原生构建及实际 GPU 运行证据如上。

在新仓库根目录复验。gpu2 和 geometryFixed1 已存在，实际运行请换新名字，程序拒绝覆盖证据目录。

```powershell
.\tools\build_gpu_identity_probe.ps1
python -B tools/debug/diagnose_gpu_geometry.py --run geometryFixed1
python -B tools/run_gpu_identity_probe.py --version 30 --run gpu2
python -B tools/run_gpu_identity_probe.py --version 33 --run gpu2
python -B tools/verify_gpu_identity_evidence.py --run gpu2
```

自测输出原文（省略逐项用例，保留最终摘要）：

```text
{"obs": "30", "expected": [20, 30, 40, 255, 220, 230, 240, 255], "actual": [20, 30, 40, 255, 220, 230, 240, 255], "identity": true}
{"obs": "33", "expected": [20, 30, 40, 255, 220, 230, 240, 255], "actual": [20, 30, 40, 255, 220, 230, 240, 255], "identity": true}
gpu_identity_summary: obs=30, identity_cases=13, negative_controls=2, thresholds_unchanged=True, obs_processes_launched=0
gpu_identity_summary: obs=33, identity_cases=13, negative_controls=2, thresholds_unchanged=True, obs_processes_launched=0
gpu_identity_evidence: obs=30, positive=13/13, negative_controls=2/2, positive_max_rgb_error=0, alpha_error=0, formats=RGBA8/BGRA8/RGBA16F, includes_4K=True
gpu_identity_evidence: obs=33, positive=13/13, negative_controls=2/2, positive_max_rgb_error=0, alpha_error=0, formats=RGBA8/BGRA8/RGBA16F, includes_4K=True
same_executable_sha256=8eb4079e41c199f55c498f45cec61e79aab9e986767d16b2a82a482e52abebfe
scope=offscreen_libobs_D3D11_texture_shader_readback; OBS_filter_chain_camera_HLG_Log_preview_and_4K60_performance=unverified
```

如需验证旧回路确实能失败，另取新 run 名，使用 debug 工具的 --executable/--effect 指向上述 before-geometry 私有文件；预期 33 输出不一致并退出 1。这是故意保留的失败回归，不是当前交付结果。

## 边界与下一步

本轮的 sRGB 往返只验证 GPU 纹理视图和 framebuffer 配对，不等于 BT.709 transfer、HLG、S-Log2/3 或相机还原正确；浮点原样传递不意味着 P2 色彩算法已在 GPU 上实现。

尚未进入 obs_source_process_filter 的实际源/滤镜合成、OBS_SOURCE_SRGB、不同源色彩空间选择、预乘 alpha 合成或真实视频源；不能用本轮结果决定 HLG/Log 单趟渲染策略。CPU staging 读回仅用于校验，不是产品预览传输方案。

4K 只是单帧像素正确性，没有测 4K60、gpu_ms、浸泡内存、帧延迟或预览/节目输出对齐。没有改动原定性能判据。没有启动、关闭或操作客户 OBS，未提交。

下一步在隔离 OBS 的原生源 → 自定义滤镜 → 输出读回链上复用同一像素集合，验证源标记、颜色视图和 alpha 行为；通过后再进入调色算法、性能与预览验证。P4 继续未通过。

## 2026-11-30 更新：原生源与滤镜链

同一 EXE 在 OBS 30.0.0/33.0.3 各通过 18 个恒等正例，RGB/alpha 最大误差均为 0；各 1 个 SRGB 标记错误反例检出 RGB 65 的偏差。禁用后逐字节等于基线，包含 direct/回退、raw/预乘透明度、两级滤镜、浮点与 4K 单帧。详见[调用链证据](60-p4-native-source-filter-identity.md)。这是嵌入 libobs 的私有合成源，不是相机/同源持续跨帧/4K60 或预览证明。P4 未通过，下一步持续源跨帧及缓存验证。
