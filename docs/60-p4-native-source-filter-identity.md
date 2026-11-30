# P4 原生源与滤镜链恒等验证

2026-11-30。隔离技术原型，不是产品验收通过。

## 本轮结果

同一 Windows EXE 分别动态加载私有 OBS 30.0.0 / 33.0.3 的 libobs 与 D3D11 后端，注册原创合成输入源和原创恒等滤镜，实际调用 obs_source_video_render、obs_source_process_filter_begin_with_color_space 和 obs_source_process_filter_tech_end。没有启动 obs64.exe，没有读取客户场景或配置。

两端各 18 个正向用例通过，滤镜启用相对未挂滤镜的 RGB/alpha 最大误差均为 0；禁用滤镜后与基线逐字节一致。各 1 个预先定义的反例正确识别：源有 SRGB 标志、滤镜没有时，预乘透明图叠加背景的 RGB 最大偏差为 65 个 8-bit 码值，alpha 误差为 0。说明检测回路能够失败，不能只凭不透明画面判断颜色标记正确。

## 用例与判据

固定用例和阈值在 tests/reference/gpu-filter-chain-profile.v0.json，运行前已定义，未为通过测试放宽：raw 8-bit 误差 0，sRGB 8-bit 误差至多 1，双滤镜至多 2，RGBA16F 数值误差 0，alpha 全部 0；反例 RGB 至少 4。

覆盖普通源、自绘源、SRGB 标记匹配/不匹配、允许 direct 和强制中间纹理、RGBA8/BGRA8、RGBA16F 扩展负值与超白、两级滤镜、17×9 非对齐尺寸、A/B/A 数据和 3840×2160 单帧。普通源在匹配标记并允许 direct 时，实际源回调收到滤镜 effect；自绘或标记不匹配时回退。通过回调计数核对每级滤镜 begin/end 已执行，而不是只核对输出文件。

透明度分成两类：raw 运输关闭混合，以校验 alpha 和隐藏 RGB；合成测试使用夹具生成的预乘输入、ONE/INVSRCALPHA 和不透明固定背景。raw 码值合成基线另有 CPU 算式核对；sRGB 合成只证明滤镜相对基线恒等，尚无独立 CPU 线性光合成参考。因此不能推广为所有第三方源的透明度兼容证明。

A/B/A 每轮新建源与滤镜图，避免同帧缓存干扰；不证明同一持续运行源跨 video_tick 的缓存更新。RGBA16F 在 SRGB_16F 工作空间测试，不证明 HDR 输入或色域转换。4K 为单帧正确性，不是 4K60、gpu_ms、延迟或浸泡测试。

## 夹具修正和失败记录

初次着色器字段使用 HLSL 保留字 point，编译失败后改名。曾将 obs_wait_for_destroy_queue 的返回值误当作成功标志；它表示有无任务被处理，现改为等待后核对自定义对象存活计数为 0。结果 JSON 改成先缓存、完整行输出，避免 libobs 日志插入 JSON。

后续可稳定复现的 0xc0000005 发生在所有像素捕获和 JSON 输出之后。阶段标记排除队列等待与 JSON 输出，定位为夹具错误调用 obs_reset_video(nullptr)：30 的接口直接访问视频配置字段。移除此调用，由 obs_shutdown 正常结束核心后，原始用例及两端全套通过。调试标记已清除，失败证据保留在 review/runtime-private/gpu-chain-30-chainFirst1 至 chainFirst5。不是已安装 OBS 的崩溃结论。

## 可复核命令与输出原文

在本仓库 PowerShell 执行；重跑时换一个不存在的 run 名，不覆盖旧证据：

```powershell
.\tools\build_gpu_identity_probe.ps1 -FilterChain
python -B tools/run_gpu_filter_chain_probe.py --version 30 --run chain1
python -B tools/run_gpu_filter_chain_probe.py --version 33 --run chain1
python -B tools/verify_gpu_filter_chain_evidence.py --run chain1
```

已运行的摘要原文：

```text
gpu_chain_summary: obs=30, positive=18, negative=1, source_filter_api=True, obs64_launched=0
gpu_chain_summary: obs=33, positive=18, negative=1, source_filter_api=True, obs64_launched=0
gpu_chain_evidence: obs=30, positive=18/18, negative=1/1, positive_max_rgb_error=0, alpha_error=0, disabled_equals_baseline=True, includes_4K=True
gpu_chain_evidence: obs=33, positive=18/18, negative=1/1, positive_max_rgb_error=0, alpha_error=0, disabled_equals_baseline=True, includes_4K=True
scope=private_embedded_libobs_synthetic_source_filter_chain; live_camera_4K60_and_product_acceptance=unverified
```

最终原生 EXE SHA256：5dbe42c0ddff7a0ef9da5f3604f22c5b06baeafbd09309a8984ca04d7c5389a8。两端 result.json 固定 EXE、effect、profile 和各自 obs.dll 的 SHA256；每个用例保留输入/三类读回 buffer、stdout/stderr 和文件哈希。独立复核脚本重新计算原始像素差、禁用一致性、用例清单、回调与哈希，不启动 OBS。私有证据位于 review/runtime-private/gpu-chain-{30,33}-chain1，不进入发布包。

## 接口来源和边界

只参考公开接口与本地对应版本 SDK 实现核对行为，effect 和夹具原创：[OBS Sources API](https://docs.obsproject.com/reference-sources)、[Graphics API](https://docs.obsproject.com/graphics)。未移植旧产品代码或第三方着色器。构建使用 OBS 30 公共头文件；同一二进制在两个实际运行库上验证，不等同于所有版本均支持。

P4 继续未通过，正式 18 项验收状态不变。本轮未提交、安装或操作客户 OBS。下一步优先验证持续运行的同一源跨帧 A/B/A、滤镜开关和参数状态变化，确认没有旧帧/缓存污染，再开展调色数学迁移、性能及预览。

## 2026-11-30 更新：同一源跨真实视频 tick

同一持续源/滤镜对象图完成 A/B/A 与滤镜开关，两端各 7 正例、1 冻结输入反例、72 步，正例 RGB/alpha 零误差，同帧重复一致，反例各 4 个 B 步全部检出。源/滤镜 tick 与帧时间递增，含两级滤镜、浮点和 4K 读回，详见[持续源证据](61-p4-persistent-source-frame-validation.md)。不代表真实设备、节目输出、4K60 或 settings→GPU 参数路径已验证，P4 未通过。下一步参数更新到 GPU uniform 的跨帧一致性。
