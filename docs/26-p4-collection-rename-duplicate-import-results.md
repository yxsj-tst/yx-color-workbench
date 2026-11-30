# P4 原生集合改名、复制与导入：双端实测

日期：2026-11-29。范围：OBS 30.0.0 / 33.0.3 的独立便携测试配置。三种操作已实际执行；发现重复身份风险，生产上下文判定仍未通过。

## 操作与证据来源

在两版 OBS 的原生场景集合菜单中操作：

1. P4-A 改名为 P4-A-Renamed，保留保存文件快照。
2. 原生“复制”创建 P4-Duplicate，保留副本快照。
3. 将已保存的改名集合快照交给 OBS 原生导入器。拒绝自动扫描其他软件，只选择测试 JSON。OBS 为导入副本命名 P4-A-Renamed 2。
4. 实际切换到导入副本，记录 preload/load 事件。
5. 切回原集合，通过界面将名称还原为 P4-A，正常关闭测试 OBS。

GUI 操作使用 computer-use 的窗口绑定与界面观察，只针对便携测试进程。所有源均为合成空场景，没有开始推流、录制或虚拟摄像机。

临时插件仅新增 YX_P4_SHOW_UI 开关，让隐藏启动的测试宿主显示交互窗口；使用的公共 API、测试元数据格式和记录逻辑不变。两端 GUI 版本 DLL SHA256 均为 `f49481bf4a9f77aa2c6d84e07ab5e4aa5cf29dd63d9ed6e59342f71c60387a01`。上一轮 DLL 保留在 runtime-private/p4-context-probe-baseline.dll，历史记录中的原始哈希不改写。

## 结果

| 操作 | OBS 30.0.0 | OBS 33.0.3 |
|---|---|---|
| 改名 | 保留自有上下文 ID | 保留自有上下文 ID |
| 原生复制 | 自有上下文 ID 被复制 | 自有上下文 ID 被复制 |
| 原生导入测试 JSON | 上下文 ID 与源 UUID 均被保留 | 上下文 ID 与源 UUID 均被保留 |
| 导入后加载 | preload 读到已有元数据 | preload 读到已有元数据 |
| 回调次序 | 改名主要出现保存和 RENAMED | 改名还出现 CLEANUP、preload/load、CHANGED |
| 最终清理 | 原集合改回 P4-A，正常卸载 | 原集合改回 P4-A，正常卸载 |

保存文件中，30.0.0 的原生复制副本场景源 UUID 与原件不同；本轮 33.0.3 的复制文件快照仍保留原场景源 UUID，且初始 JSON 的 name 在 UI 名称更新后仍一度保持旧名。因此不能跨版假设复制一定重置已保存的源 UUID，也不能把瞬时文件名/name 当作身份判据。记录器没有采样实时内存源 UUID，这个观察限定于实际保存文件与当前最小夹具，不据此诊断 OBS 普遍缺陷。

导入时未在当前记录的前端事件子集中观察到专用 IMPORT/DUPLICATE 事件；真正切换到导入集合后才出现 load/changed 序列。不把“没有观察到专用事件”推广为所有 OBS 接口都没有相关能力。

## 原始事件节选

30.0.0 改名与复制：

```text
7 save_callback saving=true context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-A-Renamed
8 event COLLECTION_RENAMED context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-A-Renamed
11 save_callback saving=true context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-Duplicate
13 event COLLECTION_CHANGED context=79ce4f11-dfde-48ca-8388-fe8a4c3f6499 collection=P4-Duplicate
```

33.0.3 改名与复制：

```text
10 event COLLECTION_CLEANUP context=77fee4b5-8a15-4216-9ca7-5e4c71adeee3 collection=P4-A-Renamed
11 preload existing_metadata context=77fee4b5-8a15-4216-9ca7-5e4c71adeee3 collection=P4-A-Renamed
15 event COLLECTION_RENAMED context=77fee4b5-8a15-4216-9ca7-5e4c71adeee3 collection=P4-A-Renamed
19 preload existing_metadata context=77fee4b5-8a15-4216-9ca7-5e4c71adeee3 collection=P4-Duplicate
22 event COLLECTION_CHANGED context=77fee4b5-8a15-4216-9ca7-5e4c71adeee3 collection=P4-Duplicate
```

以上以空格排版，完整原始 TSV 保留于本机：

- review/runtime-private/frontend-30-gui.tsv，SHA256 `1aec586570ea6083e5086e13c553796e5fab3e05b34c5bd688fe14669ba65f6c`。
- review/runtime-private/frontend-33-gui.tsv，SHA256 `1b863511baf627f534126d7b657b5f4065275807d069c43e370358f124580161`。
- 两端改名、复制和导入快照为 runtime-private/gui-{30,33}-{renamed,duplicate,imported}-snapshot.json。

## 风险判定和只读诊断

原件、复制副本、导入副本在两端分别出现同一上下文 ID 的三个文件。导入副本还保留了原源 UUID。因此，嵌入式上下文 ID 是持久化标记，不是足够的“原件证明”；即使源 UUID 同时相同，也不能自动放行恢复。

新增 tools/prototype_context_inventory.py，扫描指定测试集合目录，读取元数据并报告重复分组。路径和名称只定位诊断文件，不授予绑定权限。发现重复返回退出码 2，表示自动匹配应停止；未发现重复只代表当前扫描没有重复，不能证明身份连续性或保证没有隐藏副本。

```powershell
python -B tools/verify_collection_gui_evidence.py
python -B tools/prototype_context_inventory.py --scenes review/runtime-private/config/obs-studio/basic/scenes
# 第二条预期返回 2：本次故意保留了重复身份样本。
```

校验输出原文：

```text
collection_gui: obs=30.0.0, rename=preserved, duplicate_context=copied, import_context_and_source=copied
duplicate_saved_source_uuid_changed=true, ambiguous_files=3, auto_match=blocked_by_diagnostic
collection_gui: obs=33.0.3, rename=preserved, duplicate_context=copied, import_context_and_source=copied
duplicate_saved_source_uuid_changed=false, ambiguous_files=3, auto_match=blocked_by_diagnostic
evidence=verified; production_context_identity=unresolved; p4_gate=not_passed
```

诊断门禁尚未接入产品命令处理器，本轮没有证明真实写入通道已拦截。被冻结的领域契约保持不变；这次运行证据要求后续实现处理歧义，不能以同 UUID 自动认定原件。

## 下一步

实现隔离的上下文登记与歧义门禁原型：连接时读取已知集合清单，重复或未知身份不开放写入；调试人员显式将副本登记为新上下文，不改写原件、不自动继承旧绑定。验证确认前后身份和恢复点，再决定是否满足集合身份项。完整身份方案通过前，暂不进入参数事务原型。

本轮结束只剩客户 OBS 原进程 PID 30748；两个测试 OBS 均正常退出。没有向第三方上传日志、没有修改客户集合或安装目录，没有提交或推送。
