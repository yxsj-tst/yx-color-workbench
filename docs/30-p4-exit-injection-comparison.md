# 2026-11-29：OBS 33 中断方式对照

## 结果与边界

仅在隔离便携 OBS 33.0.3、checkpoint 中断点比较 ExitProcess(77) 与 TerminateProcess(GetCurrentProcess(),77)，每种三轮，使用同一 DLL。没有操作客户 OBS，没有更改产品退出逻辑。

ExitProcess 三轮主进程均消失，但均观察到同路径、同测试集合命令行的直接子进程残留，线程数为零。TerminateProcess 三轮未观察到对应残留。新增直接子进程采样的第三轮在主进程退出后两次采样均复现差异。这说明中断方式影响残留现象，但没有证明 DLL detach 死锁、子进程用途或具体模块根因。

最初仅检查主 PID，得到“未复现”的局部观察；扩大到直接子进程后发现遗漏，因此不能使用仅主 PID 的绿色结果宣称清理完整。

| 模式 | 轮次 | 主 PID | 零线程直接子 PID | 恢复 |
|---|---|---|---|---|
| ExitProcess | exitA1 | 24288 | 38152（后续总表查得） | 5/5，零写入 |
| ExitProcess | exitA2 | 36360 | 25936（后续总表查得） | 5/5，零写入 |
| ExitProcess | exitA3 | 34928 | 36884（两次自动采样） | 5/5，零写入 |
| TerminateProcess | exitB1 | 33040 | 未观察到（后续总表） | 5/5，零写入 |
| TerminateProcess | exitB2 | 34572 | 未观察到（后续总表） | 5/5，零写入 |
| TerminateProcess | exitB3 | 33504 | 无（两次自动采样） | 5/5，零写入 |

所有六轮中断码为 77，恢复退出码为 0。两次 DLL 独占读取均成功，但它不是覆盖/映像解除测试；原 WinError 32 未在本轮复现，仍未解决。旧零线程对象仍在，没有请求强杀或清理。

## 变更与证据

仅调试探针增加可选自进程终止模式，默认保留原 ExitProcess。运行器增加 --interrupt-mode 和 --observe-exit，记录主 PID、直接子进程、线程数及独占读取错误码。没有改登记或恢复判据。

构建输出原文：

```text
prototype_frontend_events.c
SHA256 6D887CF3A6D33199E06C68BA51B2C0B4F341F1CE0CF8CFF23695F9964162E7E6
```

第三组核心输出原文（完整 PID/命令行在私有 JSON 中）：

```text
recovery_case: obs=33, case=checkpoint, status=checkpoint_only_no_registration, checks=5/5, writes=0
recovery_summary: obs=33, cases=1, checks=5, writes=0
```

以上两行每个模式各输出一次。六轮合计恢复检查 30/30，零写入；不等于完整恢复矩阵重新通过。

可粘贴复现命令（标签必须未使用；仅启动隔离宿主）：

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_registration_recovery_probe.py --version 33 --run exitA4 --case checkpoint --interrupt-mode exitprocess --observe-exit
python -B tools/run_registration_recovery_probe.py --version 33 --run exitB4 --case checkpoint --interrupt-mode terminate --observe-exit
```

实际使用标签 exitA1–exitA3、exitB1–exitB3。证据位于忽略目录 review/runtime-private/recovery-33-{标签}-checkpoint/，含 interrupted.exit.json、recovery.exit.json、原始 TSV、快照和 result.json。第三轮起 JSON 包含 direct_children；前两轮结论结合后续 CIM 总表。

## 下一步

先确认这个同命令行子进程的启动来源和生命周期，再选择正式故障注入方式；不将 TerminateProcess 当产品修复。原 DLL 覆盖失败需要独立写访问/映像句柄证据。P4 仍未通过，OBS 30、其他中断点和物理断电本轮未测。
