# 2026-11-29：探针 DLL 的残留映像映射归属

## 已确认

7 个旧隔离测试留下的零线程 obs64 进程对象，均仍含目标探针 DLL 的 MEM_IMAGE 映射。通过 VirtualQueryEx 遍历这 7 个对象的地址空间，再以 GetMappedFileNameW 取得映射文件名，使用 QueryDosDeviceW 将目标 D: 路径转换为设备路径后精确比较。不是只按 DLL 名字或进程名猜测。

目标：review/runtime-private/obs-33.0.3/plugins/p4-context-probe/p4-context-probe.dll。

| 残留 PID | 父 PID | 映射基址 | 类型 |
|---|---|---|---|
| 38152 | 24288 | 0x7ffea5770000 | MEM_IMAGE |
| 25936 | 36360 | 0x7ffea5770000 | MEM_IMAGE |
| 36884 | 34928 | 0x7ffea5770000 | MEM_IMAGE |
| 37316 | 37556 | 0x7ffea5770000 | MEM_IMAGE |
| 29520 | 28328 | 0x7ffea5770000 | MEM_IMAGE |
| 27056 | 43612 | 0x7ffea5770000 | MEM_IMAGE |
| 39456 | 35752 | 0x7ffea5770000 | MEM_IMAGE |

因此已确认目标 DLL 的残留映像映射归属，结合上轮真实覆盖 WinError 32，有了具体占用证据。零线程或零句柄不等于地址空间和映像映射已经释放。尚未释放这些映射，不能宣称覆盖失败已修复；也不能宣称这是全部系统占用者，因为本轮仅查询可精确确认隔离路径的对象。

## 方法、权限与限制

新增 tools/inspect_isolated_dll_mappings.py，只读打开指定路径的隔离 OBS 33 进程，查询地址区域与文件映射；不读客户进程内存、不写入目标进程、不卸载模块、不关闭远端句柄、不启动或终止 OBS。只使用进程查询与读权限，所有本地进程句柄均关闭。

文件名查询部分失败：前 3 个对象各 67 个映射分配未返回文件名，后 4 个对象数量见原始 JSON；这不影响目标 DLL 的精确命中，但不能据此宣称完整解析了全部映射。此前路径已为空的 4 个旧对象未纳入查询，也没有把它们当作无映射。

官方 API 依据：[VirtualQueryEx](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualqueryex)、[GetMappedFileNameW](https://learn.microsoft.com/en-us/windows/win32/api/psapi/nf-psapi-getmappedfilenamew)。本轮没有使用 Restart Manager 的关闭/重启接口。

## 实测命令与原始输出

```powershell
python -B tools/inspect_isolated_dll_mappings.py --run read1
```

```text
dll_mapping: pid=38152, threads=0, matches=1, open_error=0, mapped_allocations=264
dll_mapping: pid=25936, threads=0, matches=1, open_error=0, mapped_allocations=264
dll_mapping: pid=36884, threads=0, matches=1, open_error=0, mapped_allocations=264
dll_mapping: pid=37316, threads=0, matches=1, open_error=0, mapped_allocations=263
dll_mapping: pid=29520, threads=0, matches=1, open_error=0, mapped_allocations=263
dll_mapping: pid=27056, threads=0, matches=1, open_error=0, mapped_allocations=263
dll_mapping: pid=39456, threads=0, matches=1, open_error=0, mapped_allocations=263
mapped_processes=7/7
```

完整原始数据：review/runtime-private/dll-mappings-read1/result.json，含 PID、父 PID、线程数、映射基址、类型与设备路径。复跑使用新标签，不覆盖原证据。

只读复核已保存证据：

```powershell
$e = Get-Content review/runtime-private/dll-mappings-read1/result.json -Raw | ConvertFrom-Json
$e.results | Select-Object ProcessId,ParentProcessId,ThreadCount,@{n='matches';e={$_.matching_regions.Count}}
```

没有 C/DLL 源码变更，因此未新构建或部署。客户 OBS PID 30748 仍在运行，未操作客户场景或插件目录。未提交、未推送。

## 下一步

进一步只读定位持有这些残留进程对象或快照的句柄归属，再判断能否安全释放。不能盲目远端关句柄、卸载映像、强杀或重启电脑；客户 OBS 正在运行。P4 保持未通过，原 DLL 覆盖仍失败。

## 2026-11-29 更新：外部进程句柄已定位

两次系统句柄快照确认，Doubao / DoubaoWork 目录下的两个 aha_doctor.exe 分别持有全部 7 个目标进程对象，共 14 个句柄，见[持有者记录](36-p4-residual-process-handle-owners.md)。尚未退出这些应用或验证释放，不能视为 DLL 占用已修复。
