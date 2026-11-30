# 2026-11-29：隔离探针 DLL 实际覆盖结果

## 结果

执行真正的 shutil.copy2(source, deployed_dll)，不是独占读取，也不是写临时旁文件。OBS 30 目标覆盖成功；OBS 33 目标仍返回 WinError 32。两端覆盖前后 SHA256 均保持一致：6d887cf3a6d33199e06c68ba51b2c0b4f341f1ce0cf8cff23695f9964162e7e6。

因此原文件占用问题现在已复现，状态应为“仍存在”，不能再写成仅未验证，也不能将 termMatrix1 的无新增残留等同于已有文件占用已解除。没有证明哪个对象持有该文件；零线程对象仍是相关观察，不是句柄归属证据。

## 安全范围与证据

仅对 review/runtime-private 下两套便携宿主的 p4-context-probe.dll 操作。先查询进程，两个指定宿主路径均无非零线程的 OBS；旧零线程对象仍在。源文件与目标原内容哈希相同后，先复制完整备份，再执行与运行器部署相同的 copy2。OBS 33 失败后重新核对目标哈希未变，没有清理、重试、删除、改名或强杀。客户 OBS 与客户插件目录未操作。

原始证据：review/runtime-private/dll-overwrite-actual1/，含两份原 DLL 备份、processes-before.json 和 result.json（含错误原文及目标路径）。

实际命令与输出原文：

```powershell
python -B tools/probe_isolated_dll_overwrite.py --run actual1
```

```text
dll_overwrite: obs=30, success=True, winerror=0, bytes_preserved=True
dll_overwrite: obs=33, success=False, winerror=32, bytes_preserved=True
```

进程退出码为 1，明确保留失败判定。复跑需改为未使用标签；工具只接受相同字节覆盖，遇活动隔离宿主会拒绝。没有新 DLL 源码变更，因此未重新构建。未提交、未推送。

## 下一步

需要定位旧隔离宿主映像/文件占用的实际归属，才能判断如何释放。新建干净便携目录只能用于对照，不能作为原占用已解决的证据。现有宿主不能作为可更新、可交付状态；P4 整体仍未通过。

## 2026-11-29 更新：残留映像归属已确认

只读地址空间查询确认 7 个旧隔离零线程对象均仍映射目标 DLL（MEM_IMAGE），见[映射归属记录](35-p4-dll-mapped-object-owners.md)。尚未释放映像或定位外部句柄持有者，覆盖问题仍未修复。

## 2026-11-29 更新：原路径覆盖现已成功

actual2 复核时历史持有者与残留对象已消失，原 OBS 33 路径真实 copy2 覆盖成功，哈希完整。详见[解除记录](37-p4-dll-lock-release-confirmation.md)。保留本页 actual1 的失败结论作为历史证据。
