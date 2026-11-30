# P4 GPU 参数保存与新进程重载

2026-11-30。隔离原型，不是产品验收通过。

## 结果

OBS 30.0.0 和 33.0.3 分别完成 7 个正例、1 个修改参数文件的反例，每端 16 个独立原生进程。每个用例先保存实际源/滤镜对象图并正常退出，再启动新进程加载；正例加载后与保存前的读回 buffer 逐字节相同，重启像素差为 0。相对独立 CPU 参考，8-bit RGB 最大误差 1 个码值、half 与 alpha 误差 0，沿用既有预定阈值。

初始默认值、非默认值、显式归零、清除用户值后的默认值、禁用状态、两级不同参数及 4K 捕获均覆盖。默认值未被保存成显式用户覆盖值，滤镜参数/revision、enabled、类型与本次对象 UUID 顺序在重载前后保持。UUID 只证明这份私有对象图的普通重载，不升级为集合复制/导入或产品身份协议证明。

禁用用例在新进程先验证原来的旁路画面，再显式启用并捕获，像素符合已保存的 0.25 增益，不需要重发参数。加载阶段参数更新命令为 0，每个滤镜回调状态仅有一次 create 初始化；重新启用是显式状态操作，不算参数重放。

反例将单级非默认参数从 0.25 改为 1，保持其余文件内容，包括实验 revision。新进程加载后像素与原确认画面不一致，独立检查检出。原生加载并未拒绝该文件；这证明检查能发现语义错误，不代表产品已实现完整性保护或拒绝篡改。

## 实现与证据链

新增 gpu_settings_persistence_probe.cpp，沿用上一轮原创 gain effect 和源/滤镜辅助代码，未改动或重建旧实验 EXE。新增构建开关 -SettingsPersistence。

保存阶段通过 obs_source_update / obs_source_reset_settings 应用固定实验序列，等待真实 video_tick、延迟 update 回调与对应 revision 后捕获。随后调用 obs_save_source 取得实际对象图，再用 obs_data_save_json 写入私有 JSON；没有由驱动把预期增益拼成假保存结果。进程正常结束后，驱动等待退出码 0，再创建第二个原生进程。

加载阶段通过 obs_data_create_from_json_file 和 obs_load_private_source 创建新对象图，仅从文件初始化实验增益。没有调用 obs_source_update / reset_settings 或重放增益序列来纠正加载结果。首次读回不覆盖文件中的 enabled；对禁用样本追加显式启用检查。roundtrip JSON 在追加启用前从实际加载对象重新保存，用于对照类型、UUID、settings、滤镜顺序和 enabled。

输入图案、尺寸、格式、图形标记与运行库由固定测试上下文提供；本轮保存的是实验源/滤镜图，不是相机设备和 OBS 视频全局配置。每个阶段仍是私有嵌入 libobs，无 OBS 主程序、客户场景或设备模块。

## 用例与判据

tests/reference/gpu-settings-persistence-profile.v0.json 在执行前固定。复用上一轮序列的目标点：

| 用例 | 保存状态 |
|---|---|
| ordinary_raw_direct | 初始默认，gain 无用户值 |
| ordinary_srgb_direct | revision 2，gain 0.25 |
| rgba_alpha_raw | revision 8，gain 0，alpha 保留 |
| bgra_alpha_srgb | revision 7，清除用户 gain 后默认 1 |
| rgba16f_extended | revision 5，gain 0.25，禁用；加载后再启用 |
| two_filters_rgba16f | revision 2，两级分别 0.25 / 0.5 |
| 4k_rgba_srgb | revision 2，4K 捕获，gain 0.25 |
| negative_tampered_gain | 保存原图后另改文件 gain 为 1，预期检出差异 |

正例要求保存前后逐字节一致，且各自符合 CPU 参考；不是仅证明两次同样错误。保存过程中产生的中间帧、加载首帧和追加启用帧都由独立脚本复核。对 raw/sRGB 8-bit 算术量化阈值为 1，RGBA16F 数值阈值 0，alpha 0；反例 RGB 至少偏差 4。没有修改阈值。

## 复核命令与输出原文

在新仓库根目录 PowerShell 执行；重跑 GPU 使用新 run 名，已有目录不会覆盖：

```powershell
.\tools\build_gpu_identity_probe.ps1 -SettingsPersistence
python -B tools/run_gpu_settings_persistence_probe.py --version 30 --run persist2
python -B tools/run_gpu_settings_persistence_probe.py --version 33 --run persist2
python -B tools/verify_gpu_settings_persistence_evidence.py --run persist2
```

本次摘要原文：

```text
persistence_summary: obs=30, positive=7, negative=1, workers=16, load_parameter_commands=0, obs64_launched=0
persistence_summary: obs=33, positive=7, negative=1, workers=16, load_parameter_commands=0, obs64_launched=0
persistence_evidence: obs=30, positive=7/7, negative=1/1, fresh_workers=16, restart_pixel_difference=0, cpu_rgb_error=1, alpha_error=0, load_parameter_commands=0, default_user_value_and_filter_order_preserved=True, disabled_reenable_pixels=True
persistence_evidence: obs=33, positive=7/7, negative=1/1, fresh_workers=16, restart_pixel_difference=0, cpu_rgb_error=1, alpha_error=0, load_parameter_commands=0, default_user_value_and_filter_order_preserved=True, disabled_reenable_pixels=True
scope=clean_process_restart_native_graph_json; power_loss_atomicity_backup_trust_and_product_acceptance=unverified
```

最终新增 EXE SHA256：5caabe0e79f03706d14ed41675960f9efa0729592f9d7cf7df96fa08d2ca0bfe。review/runtime-private/gpu-settings-persistence-{30,33}-persist2/result.json 固定 EXE、两份 effect、profile 与 obs.dll 哈希，并保留保存/加载进程 PID、正常退出码、原生元数据、误差和各文件哈希。目录保存 saved/roundtrip JSON、反例修改文件、输入、全部 first/repeat 原始 buffer 和两阶段日志。

独立复核脚本使用上一轮独立 CPU 算式，不调用本轮驱动的预期像素函数，核对原始文件哈希、实际 JSON 投影、每阶段源/滤镜创建数、真实 tick、回调路径、加载零参数命令、默认/用户值状态、像素及反例。persist1 是追加“禁用重载后显式启用”前的中间实验，最终证据仅用 persist2，旧目录保留。

## 边界与下一步

只验证同一版本、同一台机器和正常退出后的新进程重载。没有验证 OBS 30 保存文件在 33 加载、反向加载、迁移、损坏/缺项拒绝、磁盘写满、写入中断、断电、fsync 或原子发布。obs_data_save_json 是本轮实验落盘接口，不据此替代此前产品恢复资源/保存完成确认契约。

原生加载接受可解析但语义错误的参数，实验检测依赖已知预期值；正式包仍需独立校验、兼容性和可信来源门禁。实验 revision 只是同步夹具，不等于产品 revision/事务已接入 GPU。也未实现正式调色算法、相机/HLG/Log、预览、节目输出、4K60、延迟或浸泡。

P4 和正式 18 项验收状态不变。未提交、推送、安装，未启动或关闭客户 OBS。下一步建议将这条渲染参数链衔接已验证的身份/revision 接纳门禁，先证明错误目标或过期请求被拒绝时，不调用 update 且 GPU 像素不变。

公开接口来源：[OBS Core API](https://docs.obsproject.com/reference-core)、[OBS Settings API](https://docs.obsproject.com/reference-settings)。另核对本地 OBS 30 的 obs.c 保存/加载顺序和引用计数；没有复制其实现。

## 2026-11-30 更新：接纳器与 GPU 实验衔接

复用既有严格解析/整数接纳器，经受信实验映射接到原生增益滤镜。两端各 42 请求、6 次 update；36 个拒绝/重复/查询步骤 update 次数与像素不变，6 次原生强制递交错误目标/过期/只读检查通过，现有 16 项回归通过。详见[实验桥证据](64-p4-admission-gate-gpu-bridge.md)。不是正式调色协议、完整生产身份或写权限实现，P4 未通过；下一步接纳后执行失败/确认丢失的未知状态与只读对账。
