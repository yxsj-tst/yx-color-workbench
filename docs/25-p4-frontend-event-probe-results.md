# P4 真实前端插件：集合新建、切换、保存与重启

日期：2026-11-29。状态：本轮四类前端操作双端通过；改名、复制、导入未测，集合身份接入方案尚未批准。

## 编译和隔离

tools/prototype_frontend_events.c 是原创的临时事件插件，包含 OBS 30.0.0 官方公开头文件，通过 GetProcAddress 解析公共 C API，不依赖 Qt 或私有结构。它只给测试集合的 modules.yx_p4_context 写入测试 UUID 并记录事件，不注册调色滤镜、不改变视频参数。

SDK 来自本机官方 OBS 源码仓库的 30.0.0 tag（git 对象 c5a2e2d9ac04d6fe0bc82f4087e11f675671a5fb），通过 git archive 导出到已忽略目录 sdk-30；原源码仓库未修改。使用 MSVC 14.44 / Windows SDK 10.0.26100.0，构建命令：

```powershell
./tools/build_frontend_probe.ps1
```

最终构建原始输出节选：

```text
prototype_frontend_events.c
正在创建库 .../p4-context-probe.lib 和对象 .../p4-context-probe.exp
SHA256 DA2C72D4B390355E180B8965B60E6FF408A8D6B35B40C63F824E4ADC6C351F5C
```

同一 DLL 放入 30.0.0 便携根的 obs-plugins/64bit，以及 33.0.3 的 plugins/p4-context-probe。两份文件 SHA256 相同。模块仅在 YX_P4_ISOLATED=1 且指定 YX_P4_EVENT_LOG 时启用，避免意外用于普通宿主。

测试启动参数为 --portable --multi --disable-updater --disable-shutdown-check --disable-missing-files-check --profile P4 --collection P4-A，配置全部在 review/runtime-private 内。使用的测试环境变量为 YX_P4_ISOLATED、YX_P4_EVENT_LOG、YX_P4_AUTO_TASKS、YX_P4_AUTO_EXIT，不涉及用户账号或凭据；自动操作只执行保存、新建 P4-B、切回初始集合，然后通过窗口关闭请求正常退出。

## 两个发现

1. 新建集合可能不调用 preload。首版仅在 preload 更新上下文，导致新集合误继承旧 UUID。修正为：记录 COLLECTION_CLEANUP 后清空当前上下文；新集合首次保存生成新 UUID，已有集合在 preload 从 modules 数据恢复。该行为已在两端实际验证。
2. 30.0.0 在切回 A 的 preload 回调中，查询的集合名称仍可能是 B。此时只能相信回调提供的数据，不能以当前显示名称作为绑定依据。

30.0.0 原始事件节选：

```text
8  event COLLECTION_CHANGING context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-A
9  save_callback saving=true context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-A
10 event COLLECTION_CLEANUP context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-B
11 save_callback saving=true context=a2b03ff9-77f7-4b12-a523-fa454ca87ae3 collection=P4-B
20 preload existing_metadata context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-B
21 save_callback saving=false(load) context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-A
```

上面用空格排版，原始 TSV 保留在本机日志。33.0.3 在新集合操作中出现额外集合列表事件，不能依赖两版事件条数完全一致。

## 正常前端退出与再次启动

两版均观察到 EXIT 和 module_unload。再次启动独立 OBS 前端时，preload 读取已有元数据，原集合 UUID 与保存文件一致；随后再次正常退出。最终只剩客户原有 OBS 30.1.2 进程 PID 30748。

本轮只证明这个最小插件可以双端加载与卸载；不证明未来包含滤镜、GPU 或其他依赖的产品 DLL 也已兼容。

## 失败记录

- 首次测试夹具 sources 为空，没有有效场景，30.0.0 在内置 obs-websocket 的 HandleCurrentProgramSceneChanged 处崩溃。保留崩溃日志，改成含一个有效空场景的夹具后恢复。未把它归因于产品缺陷。
- 首版记录器带来上下文继承问题，修正前的 frontend-30-valid.tsv 保留作反例。
- 一次隐藏测试进程在完成记录后无法通过 CloseMainWindow 关闭，仅终止该已完成的一次性进程；不把该次运行当正常退出证据。最终版本改为测试插件主动请求 WM_CLOSE，正式记录与重启记录均完成正常卸载。
- 第一次最终版 30 测试因已有 P4-B 集合导致 add_collection=false，保留该失败记录并将旧测试 B 文件移到隔离归档位置，再执行干净新建。不修改成功判据。

## 可复核证据

```powershell
python -B tools/verify_frontend_probe_evidence.py
```

输出原文：

```text
frontend_probe: obs=30.0.0, new_collection=distinct, switch_back=preserved, restart=preserved, exit=unloaded
frontend_probe: obs=33.0.3, new_collection=distinct, switch_back=preserved, restart=preserved, exit=unloaded
same_dll_sha256=da2c72d4b390355e180b8965b60e6ff408a8d6b35b40c63f824e4adc6c351f5c
rename_duplicate_import=untested; production_identity_resolution=not_approved
```

校验器读取实际保存的 A/B 集合和四份完整事件日志，确认上下文独立、保存一致、重启恢复及卸载；不启动或修改 OBS。

完整日志在已忽略目录，SHA256：

- frontend-30-clean.tsv：567ca20dafb9c348ad67f644dc1a1e5c179d3762d6a53e5afdad180e6642e3c2。
- frontend-33-final.tsv：2f611a9c22a63beeb2e75d691336d4cdeb499cb18172d5ba9b727c68e7222903。
- frontend-30-restart.tsv：cc456b4c6c5bce3bb8e56c3e7cf88389bb5d7b23d26baa6cc5fab7a09ee0bf9f。
- frontend-33-restart.tsv：f698117bc05785620181caa0231cba81a8d8db61adc26db49b9a5a44a5d544d2。

## 下一步

使用同一记录器观察原生改名、复制与导入，重点检查复制是否保留 modules 中的 UUID、事件能否可靠区分操作。对无法证明身份连续性的情况保留人工确认，不能仅凭相同 UUID 自动应用旧绑定。完成这些边界前，继续保持集合身份方案未通过，不进入 revision 参数事务原型。
