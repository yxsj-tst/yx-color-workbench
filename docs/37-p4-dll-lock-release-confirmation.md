# 2026-11-29：原路径 DLL 占用解除复核

## 结果

本轮开始时，只读进程检查发现两个已定位的 aha_doctor.exe 和此前全部零线程 obs64 对象均已消失，只剩客户 OBS PID 30748。没有执行应用退出、Stop-Process、远端关句柄、卸载、重启电脑或任何 UI 操作；未观察到这些应用实际退出的操作者或方式。

随后对原来的两份隔离 DLL 执行真实 shutil.copy2 覆盖：OBS 30 与 OBS 33 均成功。原 OBS 33 路径没有替换为新目录，没有绕开或忽略复制操作。覆盖前已备份，覆盖前后哈希均等于源 DLL；该路径当前 WinError 32 占用已解除。

结合此前“两个 Aha Doctor 各持有七个残留对象句柄、七个对象均映射目标 DLL”的证据，本轮表现与这些外部引用消失后映像释放相符。但没有执行受控的逐个应用退出实验，不能把它写成严格单变量因果证明或断言永不复发。这里也没有证明是哪个模块创建了快照。

## 实际命令和输出原文

```powershell
python -B tools/probe_isolated_dll_overwrite.py --run actual2
```

```text
dll_overwrite: obs=30, success=True, winerror=0, bytes_preserved=True
dll_overwrite: obs=33, success=True, winerror=0, bytes_preserved=True
```

命令退出码 0。两端目标及源 DLL 的 SHA256：

```text
6D887CF3A6D33199E06C68BA51B2C0B4F341F1CE0CF8CFF23695F9964162E7E6
```

只读进程复核输出原文：

```text
ProcessId=30748
Name=obs64.exe
ThreadCount=95
ExecutablePath=C:\Program Files\obs-studio\bin\64bit\obs64.exe
```

以上为查询字段摘录，完整 JSON 见证据。没有其他 obs64.exe 或 aha_doctor.exe 被该次查询返回；不将其扩展为系统其他名字的所有进程均已检查。

## 证据与验收

忽略目录 review/runtime-private/dll-overwrite-actual2/ 保存 processes-before.json、processes-after.json、两份覆盖前备份与 result.json。保留 actual1 的失败原始证据，不覆盖历史。

只读验收命令：

```powershell
$r=Get-Content review/runtime-private/dll-overwrite-actual2/result.json -Raw | ConvertFrom-Json
$r | Select-Object version,overwrite_succeeded,bytes_preserved,@{n='winerror';e={$_.error.winerror}}
```

如果要重新执行覆盖，用新的 --run 标签；这是实际写操作，工具会先拒绝内容不一致或仍有活动隔离宿主的情况。

## 当前进度

本次 DLL 更新阻塞已解除；完整受控中断恢复矩阵仍以 termMatrix1 的双端 80/80、零写入记录为准，没有新改 DLL 或重复启动宿主。没有把原异常改判通过：ExitProcess 保留诊断用途，恢复测试默认使用自进程 TerminateProcess。

可返回 P4 原主线，下一项是人工恢复决策的状态转换和验收表，然后逐条实现。P4 整体仍未通过，人工恢复、并发、完整滤镜身份和 revision/原子事务尚未验证。客户 OBS 未操作，未提交、未推送。
