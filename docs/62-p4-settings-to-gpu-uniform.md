# P4 settings 到 GPU uniform 的跨帧验证

2026-11-30。仅为隔离技术原型，P4 仍未通过。

## 已验证的结果

OBS 30.0.0 和 33.0.3 两端，各 7 正例、1 反例、80 步（正例 70、反例 10），每步同帧读回两次。正例 8-bit RGB 相对独立 CPU 参考最大误差 1 个码值，在预定阈值内；RGBA16F 数值误差 0，所有正例 alpha 误差 0。同帧两次捕获逐字节相同。

两端各 7 个正例在清除用户值、恢复默认值后，RGB/alpha 误差均为 0。禁用期间仍能收到 settings 更新和延迟 update 回调，重新启用后使用最新值。两级滤镜使用不同增益与 revision，像素结果符合各级数学运算，没有检测到共用 effect 导致的参数串用。

故意保留 GPU 旧 uniform（始终为 1）的反例，两端各 4 个应变化步骤全部检出，最大 RGB 偏差 255；同时 settings 与 update 回调仍记录正确的新值。因此不能只凭 settings/revision 已更新宣称画面已生效。

## 实验参数和调用链

新增原创 effect gpu_settings_gain.effect，只对 RGB 乘实验 lab_gain，alpha 原样传递。默认值 1；测试值仅为 0、0.25、0.5、1。这不是曝光、美颜、相机还原或产品调色参数定义，不修改冻结契约和旧项目参数表。

每个用例保持同一个源和滤镜对象图。输入固定，避免把输入变化与参数变化混在一起。普通输入源自身使用上一轮恒等 effect，滤镜使用新的实验 effect；direct 路径由源按已设置的滤镜 effect 绘制，强制中间纹理路径则先捕获输入再处理。

控制侧在普通调用线程通过 obs_source_update 递交 lab_gain/lab_revision；视频滤镜的 .update 回调从 settings 读取新值。捕获任务进入后续 GRAPHICS 队列，只在帧时间、源 tick 都递增且回调 revision 已达到本步时读回。每次实际滤镜绘制都调用 gs_effect_set_float，不使用“数值没变就不上传”的优化。两级滤镜在各自 begin 返回之后、tech_end 之前设置自己的值，以免被内层绘制覆盖。

恢复默认值使用 obs_source_reset_settings：新 settings 只携带实验 revision，lab_gain 用户值被清除，由 .get_defaults 提供 1。记录同时核对 gain_user_value=false、settings 有效值、回调值和像素；不是仅向旧值打上“默认”标签。初次创建时由 create 初始化同一回调状态，后续变更才由真实延迟 .update 执行；记录中的 updates 包含一次创建初始化。

## 固定序列与判据

用例及阈值预先固定在 tests/reference/gpu-settings-chain-profile.v0.json。两级参数序列如下；单滤镜使用 gain 0：

| 步骤/revision | gain 0 | gain 1 | 状态 | 操作 |
|---|---:|---:|---|---|
| 0 | 1 | 1 | 开 | 初始默认值 |
| 1 | 0.5 | 1 | 开 | 更新 |
| 2 | 0.25 | 0.5 | 开 | 更新 |
| 3 | 1 | 0.25 | 开 | 显式回到 1/不同第二级 |
| 4 | 0.5 | 1 | 关 | 禁用期间更新 |
| 5 | 0.25 | 0.5 | 关 | 再次更新 |
| 6 | 0.25 | 0.5 | 开 | 相同数值、新 revision、重新启用 |
| 7 | 1 | 1 | 开 | 清除用户值，恢复默认 |
| 8 | 0 | 0.5 | 开 | RGB 归零、保留 alpha |
| 9 | 1 | 1 | 开 | 从零恢复 |

正例覆盖 raw/sRGB 普通源 direct、自绘源中间纹理、RGBA8/BGRA8 透明度、RGBA16F 负值与超白、两级浮点滤镜及 4K 单帧目标。8-bit 经增益与量化后 RGB 阈值为 1，half 数值阈值为 0，alpha 为 0，运行后没有放宽。raw 8-bit 与上一轮纯恒等的零阈值不是同一判据：本轮新增了乘法和量化。独立复核还要求恢复默认那一步正例全部零误差。

CPU 参考对 raw 码值乘增益后量化；sRGB 则解码、乘增益、编码再量化。浮点按每级 half 存储舍入。实验不混合透明背景，隐藏 RGB 与 alpha 也参与检查；不由此推导预乘合成或 HLG/Log 正确。

## 可复核命令与输出原文

新仓库根目录 PowerShell，重新跑 GPU 时换新 run 名，不覆盖现有证据：

```powershell
.\tools\build_gpu_identity_probe.ps1 -SettingsChain
python -B tools/run_gpu_settings_chain_probe.py --version 30 --run settings1
python -B tools/run_gpu_settings_chain_probe.py --version 33 --run settings1
python -B tools/verify_gpu_settings_chain_evidence.py --run settings1
```

本次输出摘要原文：

```text
settings_summary: obs=30, positive=7, negative=1, steps=80, obs64_launched=0
settings_summary: obs=33, positive=7, negative=1, steps=80, obs64_launched=0
settings_evidence: obs=30, positive=7/7, negative=1/1, steps=80, positive_rgb_error=1, positive_alpha_error=0, stale_uniform_detected=4/4, defaults_restored=True, disabled_updates_applied=True, two_filter_isolation=True
settings_evidence: obs=33, positive=7/7, negative=1/1, steps=80, positive_rgb_error=1, positive_alpha_error=0, stale_uniform_detected=4/4, defaults_restored=True, disabled_updates_applied=True, two_filter_isolation=True
scope=lab_settings_deferred_callback_uniform_pixels; grading_color_science_latency_4K60_and_product_acceptance=unverified
default_reset_pixels: obs=30, cases=7/7, rgb_error=0, alpha_error=0
default_reset_pixels: obs=33, cases=7/7, rgb_error=0, alpha_error=0
```

最终新增 EXE SHA256：7f9d4ce0a5bf1f117e53614eb635d69cb78ada184955db6b69ca1c30badb38e2。review/runtime-private/gpu-settings-{30,33}-settings1/result.json 固定 EXE、输入/滤镜 effect、profile、obs.dll 哈希，并保存逐步 settings、回调 revision/更新次数、video_tick、像素差与原始文件哈希。保留 input、first/repeat buffer、stdout/stderr 和退出码。独立脚本不调用运行驱动的 CPU 参考函数，重新以原始输入/输出计算、核对文件和元数据。

## 限制与下一步

本轮在等待回调应用后捕获，证明该状态对应正确像素；没有在等待期间逐帧捕获，也没有测接纳到首个节目生效帧的延迟、并发写入或消息合并。实验 revision 仅用于同步夹具，不代表产品 revision、事务或保存完成确认协议已经接入 GPU。

没有相机、采集卡、OBS 主程序、节目输出或正式预览传输。核心视频循环为 16×16/30fps，捕获目标可为 4K；staging/磁盘写入阻塞循环，不能宣称 4K60、gpu_ms、浸泡或现场效果通过。未覆盖 settings 存盘/进程重启重载、非法参数拒绝、真实 LUT 或色彩科学实现。

未提交、推送、安装，未启动或关闭客户 OBS。P4 和正式 18 项验收状态不变。下一步建议将实验 settings 保存、在新隔离进程重载后再次验证像素一致性，补上渲染参数持久化证据，再接正式状态门禁。

公开接口依据：[OBS Source API](https://docs.obsproject.com/reference-sources)、[OBS Settings API](https://docs.obsproject.com/reference-settings)。延迟 update 与 reset 行为另核对本地 OBS 30 的 obs-source.c，代码与 effect 为本项目实验实现。

## 2026-11-30 更新：GPU 参数保存与新进程重载

通过 OBS 原生源/滤镜保存加载接口，两端各 7 正例、1 改错参数反例、16 个独立进程完成。正例重载前后像素逐字节一致，加载零参数更新命令；默认用户值状态、滤镜顺序和禁用后再启用检查通过。CPU RGB 最大误差 1、alpha 为 0，详见[新进程重载证据](63-p4-gpu-settings-process-reload.md)。仅正常退出、同版本私有实验，不证明断电原子性、可信备份或正式产品状态门禁；P4 未通过。下一步渲染链与身份/revision 接纳门禁衔接。
