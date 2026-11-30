# 2026-11-29：残留进程对象的外部句柄持有者

## 已确认结果

两次只读系统句柄快照均确认：7 个已证实映射探针 DLL 的残留进程对象，每个分别被两个 Aha Doctor 进程持有一个进程句柄，总计 14 个外部句柄。

| 持有者 PID | 位置 | 文件产品/版本 | 持有目标数 |
|---|---|---|---|
| 30472 | C:/Users/Administrator/AppData/Local/Doubao/Application/app/aha_doctor/aha_doctor.exe | Aha Doctor / 1.46.0.0 | 7 |
| 20216 | C:/Users/Administrator/AppData/Local/DoubaoWork/Application/app/aha_doctor/aha_doctor.exe | Aha Doctor / 1.46.0.2 | 7 |

目标 PID：38152、25936、36884、37316、29520、27056、39456。持有者名称与文件版本来自本机元数据，不据此猜测其内部功能、行为意图或认定软件缺陷。

结合此前目标对象仍有 DLL MEM_IMAGE 映射与实际覆盖 WinError 32，现在已具备明确外部引用链线索。**尚未释放句柄或做退出持有者后的反事实验证**，不能宣称已证明它们是唯一原因或问题已修复；也未确认快照创建调用的来源。

## 查询方法与限制

新增 tools/inspect_isolated_process_handle_owners.py，读取 NtQuerySystemInformation 的扩展句柄快照。先为七个目标打开本地只读查询句柄，调用 GetProcessId 校验，再在系统快照中找到本查询进程的对应句柄，用同一对象身份匹配其他持有者。七个目标全部通过自校验后才输出归属；不依赖进程名或猜测对象类型。

这是 Windows 当前版本绑定的诊断方法，扩展句柄布局不作为正式产品契约。若系统隐藏对象身份、调用失败或本地句柄自校验不完整，工具会失败，不能输出“没有持有者”。[微软说明 NtQuerySystemInformation 可能变更](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntquerysysteminformation)；[GetProcessId 的查询权限](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocessid)。

不执行 DuplicateHandle、不关闭远端句柄、不请求终止或调试附加，不读进程内存。只查询持有者映像路径和文件版本。本地临时目标/元数据句柄全部关闭，系统全量句柄表不写入证据，只保存命中的目标记录。

两次结果稳定，但它们仍是时点快照，不涵盖非句柄内核引用或其他对象类型的间接关联。

## 命令与证据

实际运行：

```powershell
python -B tools/inspect_isolated_process_handle_owners.py --run read1
python -B tools/inspect_isolated_process_handle_owners.py --run read2
```

两次末行原始输出均为：

```text
validated_targets=7; external_process_handles=14
```

原始输出节选：

```text
process_handle: target=37316, owner=30472, handle=0xa08, image=C:\Users\Administrator\AppData\Local\Doubao\Application\app\aha_doctor\aha_doctor.exe
process_handle: target=37316, owner=20216, handle=0x16d0, image=C:\Users\Administrator\AppData\Local\DoubaoWork\Application\app\aha_doctor\aha_doctor.exe
```

证据：review/runtime-private/process-handle-owners-read{1/2}/result.json，包含目标、持有者、句柄值、访问掩码与映像路径；read1/owner-processes.json 另含持有者 PID、父 PID、创建时间和路径。内核对象地址仅在查询时比较，没有写入文件。

只读离线验收：

```powershell
$e=Get-Content review/runtime-private/process-handle-owners-read1/result.json -Raw | ConvertFrom-Json
$e.owners | Group-Object owner_pid | Select-Object Name,Count
```

## 下一步与停止边界

下一轮需要在保存应用工作并获得关闭相关应用的授权后，正常退出上述应用，检查 Aha Doctor 进程是否随之退出，再重复映射查询与实际 DLL 覆盖。只关主窗口可能不会结束后台诊断进程，不能假定释放成功。若相关应用承载当前工作会话，应先安排续接，不能自动关闭导致会话中断。

本轮未退出任何相关应用、未停止 Aha Doctor、未关闭远端句柄、未重启电脑。客户 OBS PID 30748 保持运行，未操作其场景/插件目录。没有 C/DLL 源码改动，未构建或部署；未提交、未推送。P4 继续未通过，DLL 占用未解除。

## 2026-11-29 更新：后续复核已解除

下一轮检查时两个 Aha Doctor 与全部旧零线程对象已不在列表中；未由 agent 执行退出。原两端 DLL 实际覆盖均成功，内容哈希保持，见[解除复核](37-p4-dll-lock-release-confirmation.md)。这是原路径当前占用解除证据，不是受控单变量退出实验。
