# 2026-11-29：隔离宿主退出异常栈

## 结论

已用原创 Windows Debug API 启动器捕获隔离 OBS 33.0.3 的访问异常，不附加任何现有进程。checkpoint 注入 ExitProcess 后，主线程出现 first-chance 和 second-chance c0000005，位置 Qt6Gui+0x132782。栈包含探针、ExitProcess、RtlExitUserProcess、LdrShutdownProcess、QtCore 事件处理、QtWidgets 菜单/控件析构以及 QtGui 路径。

这比此前事件日志关联更进一步：异常确实发生在注入调用的进程关闭路径内。仍不证明 Qt 本身存在产品缺陷，亦不说明正常关闭 OBS 会复现。本轮正式对照只改变中断方式：TerminateProcess 在同一调试器下返回 77，没有记录到访问异常，恢复 5/5、零写入。

零线程对象创建者尚未直接确认。DEBUG_PROCESS 捕获到的是编码器/图形检测辅助程序和 conhost；未观察到同命令行 obs64 子进程创建事件。调试器改变未处理异常及错误报告路径，不能据此排除无调试器时的 Windows 错误报告/快照路径，也不能宣称已证明它。

调试结束后的 CIM 检查仍找到零线程子对象：debugA1–A4 分别对应 37316/29520/27056/39456，父 PID 分别为 37556/28328/43612/35752。即这些对象也没有出现在本次 DEBUG_PROCESS 的创建事件中；因此调试器捕获不到创建事件不等于对象不存在。原始字段另存 exit-origin-evidence/debug-children.json，来源仍待系统级跟踪。

## 调试工具与可复现命令

本机未找到 CDB/WinDbg/ProcDump，仅有 WPR。新增 tools/trace_isolated_obs.c 作为明确的调试辅助工具，使用 CreateProcess(DEBUG_PROCESS)、WaitForDebugEvent、GetThreadContext、StackWalk64 和 DbgHelp，固定启动自身目录下 obs-33.0.3/bin/64bit/obs64.exe，要求 YX_P4_ISOLATED=1。不支持附加 PID。

```powershell
.\tools\build_frontend_probe.ps1 -TraceOnly
python -B tools/run_registration_recovery_probe.py --version 33 --run debugA5 --case checkpoint --interrupt-mode exitprocess --debug-launch
python -B tools/run_registration_recovery_probe.py --version 33 --run debugB2 --case checkpoint --interrupt-mode terminate --debug-launch
```

以上标签需尚未使用。ExitProcess 预期会使原恢复运行器的 exit==77 断言报红，保留该判据，不把异常码包装成通过。本轮实际有效栈标签 debugA4，对照 debugB1。

## 原始证据摘录

debugA4（主 PID 35752）原文节选，省略了不影响归因的地址：

```text
exception pid=35752 tid=28792 code=c0000005 first=1 address=00007FFDE6412782
frame=0 address=7ffde6412782 module=Qt6Gui offset=132782 symbol=QBrush::isOpaque displacement=272 module_error=0 symbol_error=0
frame=28 address=7fff5024026d module=ntdll offset=8026d symbol=LdrShutdownProcess displacement=16d module_error=0 symbol_error=0
frame=29 address=7fff5023ef8e module=ntdll offset=7ef8e symbol=RtlExitUserProcess displacement=9e module_error=0 symbol_error=0
frame=30 address=7fff4efb17ab module=kernel32 offset=417ab symbol=ExitProcess displacement=b module_error=0 symbol_error=0
exit_process pid=35752 code=3221225477
launcher_return=3221225477
AssertionError: expected injected exit 77, got 3221225477
```

完整原文在 interrupted.debug.txt。导出符号属于最近符号加偏移，不等于源代码级函数定位；较大 displacement 的名字不作为精确函数名引用。模块加偏移和已展开的关闭调用链是本轮依据。

debugB1 运行器输出原文：

```text
recovery_case: obs=33, case=checkpoint, status=checkpoint_only_no_registration, checks=5/5, writes=0
recovery_summary: obs=33, cases=1, checks=5, writes=0
```

构建跟踪器 SHA256：0E1850ABCDC29DBE74DDAAF76E3C770397F19FC09496CF2573D8A30748D62382。未重构建探针 DLL，其 SHA256 仍为 6D887CF3A6D33199E06C68BA51B2C0B4F341F1CE0CF8CFF23695F9964162E7E6。

过程中的失败一并保留：首次构建使用错误 API 名 SetProcessKillOnExit，编译未通过，已更正为 DebugSetProcessKillOnExit。debugA1–A3 复现异常但 DbgHelp 延迟加载后报 module_error=126，栈不可用；debugA4 在调试事件时立即加载映像符号，取得 module_error=0 的可展开栈。早期失败不计为有效调用栈证据。

## 离线核对与下一步

证据均在忽略目录 review/runtime-private/recovery-33-debug{A1/A2/A3/A4/B1}-checkpoint/。A 组因原断言失败，没有运行后续恢复，不能计入恢复矩阵。B1 才有完整 result.json。

```powershell
python -B tools/verify_debug_exit_evidence.py
```

下一项建议将 ExitProcess 登记为不适用的中断注入方式，以自进程 TerminateProcess 在 OBS 30/33 重新验证完整八场景恢复矩阵。它只是测试方法调整，不改变产品退出方式、不强杀客户进程，也不代表原 DLL 覆盖问题已修复。零线程来源若需最终确证，仍需无调试器的系统进程创建/快照跟踪。

未提交、未推送；客户 OBS 未操作。P4 未通过。
