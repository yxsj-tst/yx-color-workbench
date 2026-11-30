# 2026-11-29：退出中断与系统崩溃事件关联

## 本轮结论

读取现有 Windows Application 事件，不重新启动 OBS。exitA1/A2/A3 的主 PID 分别为 24288/36360/34928，均精确匹配 Event 1000：Qt6Gui.dll 6.11.1.0、异常 c0000005、偏移 0000000000132782。对应直接子对象分别为 38152/25936/36884，均零线程、零句柄，具有相同测试命令行。exitB1/B2/B3 在本次查询窗口中没有匹配主 PID 的 Event 1000，也未观察到对应子对象。

这把问题范围从普通退出残留缩小到 ExitProcess 注入相关的访问异常。事件中的出错模块不是根因结论；没有堆栈，不能确定是 Qt 缺陷还是不安全终止引起的收尾异常。父进程返回 77 也不能证明它未发生系统记录的异常。

子对象由谁创建仍未证实。零线程、零句柄、相同命令行与进程快照/错误报告流程相容，但没有进程创建调用栈或系统跟踪，不将此推断写成 WER 已确认归因。旧子对象仍在；未请求终止或清理。

## 源码与配置检查

读取官方 33.0.3 的 [CrashHandler_Windows.cpp](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/utility/CrashHandler_Windows.cpp)、[CrashHandler.cpp](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/utility/CrashHandler.cpp)、[obs-main.cpp](https://github.com/obsproject/obs-studio/blob/33.0.3/frontend/obs-main.cpp)，在这三个文件中未检出 CreateProcess / RtlClone / PssCapture 直接创建路径。这是有限范围检查，不代表整个 OBS 及依赖都没有相关路径。源码快照仅保存于私有证据目录，不纳入产品实现。

本机旧源码检出不含 33.0.3 tag，且有原有未提交改动，未改动或切换该检出；改用官方指定 tag 原文件核对。

只读查询发现 obs64.exe 专用 IFEO、SilentProcessExit 与 HKCU LocalDumps 注册表项不存在，没有改全局错误报告配置。WER Archive 首轮返回其他安装的历史报告，未用于本结论；ReportQueue 未找到匹配隔离路径的报告。没有取得 dump。

## 可复核证据

仅保存隔离路径的七条 Event 1000（含早期 matrix 运行），以及六个测试主 PID 对应的直接子对象字段：

- review/runtime-private/exit-origin-evidence/application-events.json
- review/runtime-private/exit-origin-evidence/children.json
- 既有 recovery-33-exit{A/B}{1/2/3}-checkpoint/ 证据。

只读验收命令：

```powershell
python -B tools/verify_exit_origin_evidence.py
```

实际输出原文：

```text
exitA1: parent=24288, event1000=True, zero_thread_children=1, recovery_writes=0
exitA2: parent=36360, event1000=True, zero_thread_children=1, recovery_writes=0
exitA3: parent=34928, event1000=True, zero_thread_children=1, recovery_writes=0
exitB1: parent=33040, event1000=False, zero_thread_children=0, recovery_writes=0
exitB2: parent=34572, event1000=False, zero_thread_children=0, recovery_writes=0
exitB3: parent=33504, event1000=False, zero_thread_children=0, recovery_writes=0
origin=unproven; correlation=ExitProcess/Qt6Gui_access_violation/zero_thread_child
```

该命令核对已保存证据，不是重新复现。未测试 DLL 覆盖、没有新构建或部署，因为本轮只增加离线证据核对脚本。客户 OBS 未操作，未提交、未推送。

## 后续边界

下一项应捕获隔离宿主的进程创建/异常调用栈以确认子对象来源，或将当前结果明确登记为注入方法限制后，在 OBS 30 与 33 上重跑自进程 TerminateProcess 故障矩阵。不能将替换注入方式称为修好 OBS。P4 仍未通过，原 DLL 占用待独立验证。
