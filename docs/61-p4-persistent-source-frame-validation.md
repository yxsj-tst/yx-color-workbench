# P4 持续源跨帧与滤镜开关验证

2026-11-30。新项目隔离原型，P4 仍未通过。

## 结果

OBS 30.0.0、33.0.3 两端各 7 个正例、1 个故意冻结输入的反例，各 72 个捕获步骤（正例 63、反例 9），每步同帧读回两次。正例 RGB/alpha 最大误差为 0，同帧两次读回逐字节一致。反例每端 4 个应更新为 B 的步骤全部检出旧 A 帧，A 步骤保持正确。

每个用例只创建一次源和 1/2 个滤镜，9 步持续使用同一对象图。独立核对创建回调计数、对象存活数、视频帧时间、源与滤镜 video_tick 计数严格递增，结束后自定义对象全部销毁。没有手动调用 obs_source_video_tick 或 gs_texrender_reset 来绕过真实缓存生命周期。

## 方法与固定判据

沿用上一轮原创恒等 effect 和像素集合；新增 gpu_persistent_chain_probe.cpp 复用源/滤镜与捕获辅助函数，旧 gpu-filter-chain-probe.exe 和既有证据未重建。构建仅使用 OBS 30 公共头文件，同一新增 EXE 动态加载两个实际运行库。

固定序列为：A 开、B 开、A 开、B 关、A 关、B 开、A 开、B 关、A 开。每一步通过 obs_queue_task 的 GRAPHICS 队列在真实视频循环上执行，只有帧时间与源 tick 都超过前一步后才允许捕获；输入纹理选择与滤镜 enabled 状态在该任务内变更。随后调用实际源/滤镜链，读回 first 与 repeat。滤镜禁用时回调数必须为 0，启用时每级 begin/end 必须执行；同帧缓存可能减少源重复绘制，不能要求两次捕获都重新绘制源。

新增 tests/reference/gpu-persistent-chain-profile.v0.json 在执行前固定用例、开关序列和判据，未调整既有像素阈值。覆盖普通源 direct、普通源强制中间纹理、自绘源回退、BGRA8 透明像素、RGBA16F 负值和超白、两级滤镜、4K。8-bit raw 和 RGBA16F 误差阈值 0，sRGB 单滤镜至多 1、两级至多 2，alpha 全部 0；实测全部为 0。

冻结输入反例故意在首步以后不更新 C.current，仍要求按 A/B 交替判断；B 步必须出现 RGB 至少 4 的偏差。本轮是检测夹具能检出旧输入的证明，不是发现 OBS 实际缓存缺陷。

## 运行中修正的夹具问题

初跑 tick1 在进入浮点用例前被 a != b 断言拦住：原有浮点生成器没有使用 alternate 参数，旧静态测试不需要该变化。本轮仅在新驱动中对 B 的 RGB half 通道作循环置换，保留 alpha，不改动旧生成器和历史证据。

tick2 的 4K 用例在第一步报 persistent_tick_not_advanced。源可能刚好在当前视频 tick 之后创建，帧时间存在不代表新源已收到首次 tick。现将捕获门禁加强为同时等待帧时间与源 tick 递增，才允许任何读回；没有放宽像素或时间递增断言。完整通过证据为 tick3，失败目录原样保留。

## 可复核命令和输出原文

在新仓库根目录 PowerShell 执行。重跑须使用新 run 名，不覆盖现有证据：

```powershell
.\tools\build_gpu_identity_probe.ps1 -PersistentChain
python -B tools/run_gpu_persistent_chain_probe.py --version 30 --run tick3
python -B tools/run_gpu_persistent_chain_probe.py --version 33 --run tick3
python -B tools/verify_gpu_persistent_chain_evidence.py --run tick3
```

已运行摘要原文：

```text
persistent_summary: obs=30, positive=7, negative=1, frames=72, obs64_launched=0
persistent_summary: obs=33, positive=7, negative=1, frames=72, obs64_launched=0
persistent_evidence: obs=30, positive=7/7, negative=1/1, stale_frames_detected=4/4, frames=72, positive_rgb_error=0, positive_alpha_error=0, same_frame_repeat=True, source_and_filter_ticks_advanced=True
persistent_evidence: obs=33, positive=7/7, negative=1/1, stale_frames_detected=4/4, frames=72, positive_rgb_error=0, positive_alpha_error=0, same_frame_repeat=True, source_and_filter_ticks_advanced=True
scope=synthetic_persistent_graph_across_real_video_ticks; camera_program_output_4K60_and_product_acceptance=unverified
```

最终新增 EXE SHA256：f864ce38870093039545754e454fcf7762936bc4545de3a8004bddf371c856a2。每端 review/runtime-private/gpu-persistent-{30,33}-tick3/result.json 保留用例、原生元数据、逐步误差和输入/全部读回/日志/退出码哈希，并固定 EXE、effect、profile 和对应 obs.dll 的哈希。独立离线复核脚本重新读取 buffer、计算误差、检查同帧重复、真实 tick、启用路径和文件完整性，不相信驱动单独给出的通过标志。

## 范围与下一步

这是私有嵌入 libobs、同步合成纹理输入、GRAPHICS 任务内离屏捕获。没有加载相机/采集设备模块，没有 OBS 主程序、真实场景、节目输出、异步视频时间戳或产品共享纹理预览。核心视频循环设置为 16×16 / 30fps，捕获目标包含 4K；同步 staging 和磁盘写入会阻塞循环，因此不能用结果声称实时 4K60、性能或直播交付已通过。

本轮只更新测试纹理绑定和 enabled，未实现 settings→GPU uniform 的调色参数路径，也未验证 HLG/Log、输入解释变化或分辨率切换。正式 18 项验收状态不变。未提交、推送、安装或启动/关闭客户 OBS。

下一步建议验证真实滤镜 settings 更新到 GPU uniform 的跨帧一致性与恢复默认值；先使用明确的实验参数，不引入人物风格或擅改已冻结产品契约。

公开接口依据：[OBS Core API](https://docs.obsproject.com/reference-core)、[OBS Source API](https://docs.obsproject.com/reference-sources)。调度与缓存顺序另核对本地 30 SDK 的 obs-video.c/obs-source.c；没有复制其实现。

## 2026-11-30 更新：settings→回调→GPU 像素

两端各 7 正例、1 旧 uniform 反例、80 步通过，8-bit RGB 最大误差 1、half 与 alpha 为 0。清除用户值后恢复默认像素零误差；禁用期间更新、重新启用与两级浮点参数隔离通过。反例各 4 步检出 settings 正确但 GPU 错误，详见[参数到 GPU 证据](62-p4-settings-to-gpu-uniform.md)。仅实验增益、回调应用后捕获，不代表正式调色、延迟、保存重载或 4K60。P4 未通过；下一步隔离新进程保存/重载后的像素一致性。
