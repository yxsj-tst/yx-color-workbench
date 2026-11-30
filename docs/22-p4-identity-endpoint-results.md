# P4 身份探针：30.0.0 与 33.0.3 双端结果

日期：2026-11-29。P4 部分完成，Gate 未通过。

## 环境和包来源

从官方发布下载便携 ZIP，解压到已忽略的 review/runtime-private，不执行安装器，不启动 OBS 前端，不连接客户活动 OBS。

- [30.0.0 官方包](https://github.com/obsproject/obs-studio/releases/download/30.0.0/OBS-Studio-30.0.zip)：149688544 字节，SHA256 `016d659a488df07f386e8f2ce7a7db977a788db4ac65e6af1119e326a76d44bf`。该哈希为本机实算，未声称与厂商独立校验值比对。
- [33.0.3 官方包](https://github.com/obsproject/obs-studio/releases/download/33.0.3/OBS-Studio-33.0.3-Windows-x64.zip)：235774237 字节，SHA256 `18a68c325adbda6f6082d5281021a8d1e35a6432842800618e8690b71925c107`，与 GitHub release asset digest 一致。
- 探针通过 obs_get_version_string 确认运行库分别为 30.0.0 和 33.0.3。
- 当前客户 OBS 运行前后仍是 PID 30748，本轮未连接或修改该进程。

## 执行和结果

```powershell
python -B tools/prototype_obs_identity.py --obs-bin "$PWD/review/runtime-private/bin/64bit"
python -B tools/prototype_obs_identity.py --obs-bin "$PWD/review/runtime-private/obs-33.0.3/bin/64bit"
```

| 检查 | 30.0.0 | 33.0.3 |
|---|---|---|
| 重命名保持 UUID | 通过 | 通过 |
| 场景独立复制获得新 UUID | 通过 | 通过 |
| 两个场景引用同一源保持 UUID | 通过 | 通过 |
| 按 UUID 查找返回同一身份 | 通过 | 通过 |
| 跨独立进程序列化和加载保持 UUID | 通过 | 通过 |

探针使用内建场景源。不能将结果泛化为实际采集源、插件滤镜、完整场景集合或前端重启。

30.0.0 关键输出原文：

```text
phase=create, exit_code=0
P4_RESULT={"original": "3da2c70d-b33a-498c-bc84-02c9678cb93e", "renamed": "3da2c70d-b33a-498c-bc84-02c9678cb93e", "duplicate": "97e6ed96-b456-4002-abeb-c0ea876d6b14", "rename_preserves_uuid": true, "duplicate_has_new_uuid": true, "scene_references_preserve_uuid": true, "uuid_lookup_matches": true, "runtime_version": "30.0.0"}
phase=load, exit_code=0
P4_RESULT={"loaded": "3da2c70d-b33a-498c-bc84-02c9678cb93e", "runtime_version": "30.0.0"}
cross_process_save_load_preserves_uuid=true
```

33.0.3 修正后关键输出原文：

```text
phase=create, exit_code=0
P4_RESULT={"original": "7be83b05-2d6c-4e5d-b517-0827cd4f0978", "renamed": "7be83b05-2d6c-4e5d-b517-0827cd4f0978", "duplicate": "0deb9528-b85d-40ec-827f-9cfd66a8da28", "rename_preserves_uuid": true, "duplicate_has_new_uuid": true, "scene_references_preserve_uuid": true, "uuid_lookup_matches": true, "runtime_version": "33.0.3"}
phase=load, exit_code=0
P4_RESULT={"loaded": "7be83b05-2d6c-4e5d-b517-0827cd4f0978", "runtime_version": "33.0.3"}
cross_process_save_load_preserves_uuid=true
```

完整本地日志与 SHA256：

- review/runtime-private/identity-30.0.0-final.log：`b1655442c17f83aa43dc55ac691de5ec2f925eb3b00275dc0455e01c9b0465bb`
- review/runtime-private/identity-33.0.3-canvas-cleanup.log：`0bf4b2b590ffa509d9ccbdefb640e51734837c1b934f3e1a90ebfdb92e408aaa`

日志和运行包不进入版本控制。

## 生命周期问题及处理

33.0.3 首轮虽然身份断言通过、子进程退出码为零，stderr 出现 Double destroy，不能据退出码判定成功。[新版场景创建](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-scene.c)关联 main canvas，[Canvas 删除接口](https://github.com/obsproject/obs-studio/blob/33.0.3/libobs/obs-canvas.c)提供显式移除。

本轮增加能力探测：存在 obs_canvas_scene_remove 时先解除 scratch 场景关联，再释放探针持有的引用。该单项修正后错误消失，30.0.0 回归仍通过。证据支持这一清理方式对当前探针有效，不据此宣称 libobs 本身有缺陷或完整生命周期验证通过。探针同时加强判定：即使退出码为零，子进程输出 error: 也返回失败。

探针未初始化图形环境，仍有 gs_texture_destroy / graphics context 调试输出；这些不作为渲染或完整退出成功的证据。后续渲染原型必须建立正确图形上下文。

## 下一步

在两端验证最小测试输入源与测试滤镜：自有 filter_instance_id 保存、加载、重建，以及复制导致的 ID 冲突检测。它是可丢弃验证代码，不能直接当产品插件部署。此后才进入 revision 原子事务原型。

未测：31/32 中间版本、实际采集源、产品滤镜、场景集合身份、完整前端重启、GPU 渲染和双端同一插件 DLL 加载。
