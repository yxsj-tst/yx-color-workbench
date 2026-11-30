# P4 身份探针首轮记录

日期：2026-11-29。状态：部分验证通过，P4 未过 Gate。

## 环境和范围

- 产品最低版本：OBS Studio 30.0。
- 当前安装与 D:/obs-30-portable 的 obs64.exe 均为 30.1.2。
- 本轮使用当前安装的 obs.dll，在两个独立 Python 子进程中初始化 libobs；不连接 OBS 前端或活动场景。
- CMake 可用，Visual Studio 2022 BuildTools 的 MSVC 14.44.35207 可用。
- 使用内建场景源验证基础身份能力，不加载第三方模块，不建立 GPU 渲染环境。

官方 30.0.0 源码 [obs.h](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs.h) 已声明 obs_source_get_uuid、obs_get_source_by_uuid、obs_save_source、obs_load_source 和 obs_scene_duplicate；[obs.c](https://github.com/obsproject/obs-studio/blob/30.0.0/libobs/obs.c) 的保存/加载路径写入和读取 uuid。这证明 API 在最低版本存在，不代替 30.0.0 运行验证。

## 执行命令

```powershell
python -B tools/prototype_obs_identity.py --obs-bin 'C:/Program Files/obs-studio/bin/64bit'
```

探针在临时目录创建 scratch-source.json，两个子进程结束后清理；无客户配置写入。完整 libobs 输出在终端，关键输出原文如下：

```text
phase=create, exit_code=0
P4_RESULT={"original": "80a59ce6-98c5-4c94-b50b-21f48197fbe6", "renamed": "80a59ce6-98c5-4c94-b50b-21f48197fbe6", "duplicate": "4662dc4a-ef6c-415a-883a-70b036dde2a4", "rename_preserves_uuid": true, "duplicate_has_new_uuid": true}
phase=load, exit_code=0
P4_RESULT={"loaded": "80a59ce6-98c5-4c94-b50b-21f48197fbe6"}
cross_process_save_load_preserves_uuid=true
product_filter_identity=untested; scene_collection_identity=untested; full_obs_restart=untested
```

## 发现与限制

首轮误用 obs_source_duplicate 复制场景，结果返回同一身份；改用专用 obs_scene_duplicate 的 OBS_SCENE_DUP_COPY 后产生新 UUID。不可把这个修正推广为所有输入源的复制行为，后续还需实际视频源验证。

由于未初始化图形环境，场景销毁时 libobs 输出 graphics context 缺失的调试信息。本轮仅验证身份、序列化和加载，不能用它证明渲染或完整退出路径正常。

运行前后客户 OBS 进程均为 PID 30748，未被探针连接或重启。

## 后续未测项

1. OBS 30.0.0 二进制基线运行。
2. 实际视频输入源及同源多场景引用。
3. 产品滤镜实例 ID、删除重建和复制冲突。
4. 场景集合上下文身份和切换。
5. 独立测试 OBS 前端保存、退出再启动。

优先补 30.0.0 隔离二进制基线，再扩展同一探针到真实源/滤镜；暂不进入 revision 命令原型。
