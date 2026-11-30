# 2026-11-29：自进程终止恢复矩阵双端复验

## 结果

隔离 OBS 30.0.0 / 33.0.3 使用同一探针 DLL，改用 TerminateProcess(GetCurrentProcess(),77) 注入，仅终止本次运行器新建的隔离宿主。两端各 8 个场景、40 项恢复检查通过，合计 16 个场景、80 项检查，恢复写入为零。所有检查点、登记证据、源状态、上下文和其他集合均按原判据保持。

每个场景包含一个故障宿主和一个恢复宿主，共 32 个进程。故障退出码全部为 77，恢复退出码全部为 0；恢复记录均含正常 module_unload。每次退出采样未见对应主 PID 或直接子进程，DLL 独占读取成功。结束后再次按本轮 32 个 PID 及其父子关系检查，没有匹配的 OBS 进程。查询此前一小时的 Application Event 1000，没有匹配本轮 PID 的记录。

这只说明本轮受控中断与采样结果；不是物理断电、持久化断电安全、无限时长进程清理或 DLL 覆盖验证。早期 ExitProcess 零线程对象没有清理，也没有宣称其创建来源已查明。P4 整体仍未通过。

## 八个场景（两端相同）

| 场景 | 恢复分类 | 两端结果 |
|---|---|---|
| checkpoint | checkpoint_only_no_registration | 各 5/5，零写入 |
| registry | registration_pending_collection | 各 5/5，零写入 |
| save_requested | registration_pending_collection | 各 5/5，零写入 |
| collection_saved | registration_saved_unconfirmed | 各 5/5，零写入 |
| corrupt_registry | registration_corrupt | 各 5/5，零写入 |
| missing_checkpoint | checkpoint_missing_or_invalid | 各 5/5，零写入 |
| tampered_checkpoint | checkpoint_integrity_mismatch | 各 5/5，零写入 |
| identity_divergence | identity_divergence | 各 5/5，零写入 |

save_requested 的分类是本次运行观察，不代表保存时序永远产生同一状态；运行器仍按磁盘实际身份判断，不更改判据。

## 变更范围

运行器默认中断方式改为自进程 TerminateProcess，ExitProcess 保留为显式诊断选项。清除继承环境中的调试/采样开关后按 CLI 重设，结果记录 interrupt_mode 与 debug_launch。离线校验器新增 --terminate-run，核对两端八场景、日志哈希、中断方式、退出采样和最终系统检查。

没有改产品代码、探针登记逻辑、恢复判据或协议。本轮未重新编译 DLL：运行的是此前已构建的同一 DLL，部署到两套便携宿主，并由结果哈希核对。没有客户安装或提交。

## 命令与输出

实际执行：

```powershell
python -B tools/run_registration_recovery_probe.py --version 30 --run termMatrix1 --case all --interrupt-mode terminate --observe-exit
python -B tools/run_registration_recovery_probe.py --version 33 --run termMatrix1 --case all --interrupt-mode terminate --observe-exit
python -B tools/verify_registration_recovery_evidence.py --terminate-run termMatrix1
```

复跑须使用新标签，不能覆盖证据；离线验收仍可直接运行第三条。第三条还要求保存同标签 postcheck.json 的最终进程与事件核对，不能拿缺失的最终检查当通过。

两端运行器汇总原文：

```text
recovery_summary: obs=30, cases=8, checks=40, writes=0
recovery_summary: obs=33, cases=8, checks=40, writes=0
```

离线校验输出见本记录末尾。证据目录为忽略的 review/runtime-private/recovery-{30/33}-termMatrix1-{场景}/，保留 interrupted.tsv、recovery.tsv、两份 *.exit.json、登记/检查点和 result.json。最终核对为 review/runtime-private/termMatrix1-postcheck.json，查询时间 2026-11-29T13:23:47.1630550-05:00，记录窗口为此前一小时。

摘要 SHA256：

- recovery-30-termMatrix1-all-summary.json：598d4429277229dfc39ac2c296f8412e8bdf09803a4f098eb248e820460044e3
- recovery-33-termMatrix1-all-summary.json：97aec6757594a374841f76a0ae49f7ea07c4ad79c6c113d25c38c17bec7600c5
- 两端 DLL：6d887cf3a6d33199e06c68ba51b2c0b4f341f1ce0cf8cff23695f9964162e7e6

## 下一步

本轮完成“中断后保持未确认、禁止自动写入”的验证。下一项是显式人工恢复决策原型：采用 OBS 当前状态作为新起点、继续登记、或回滚前置快照各自必须满足什么身份、证据完整性和重新确认条件。先补状态转换与验收表，再实现单个路径；不直接进入调色 UI 或算法。并发目录变更、完整滤镜身份元组、生产认证、revision 和原子事务仍未验证。

## 离线验收输出原文

```text
registration_recovery: obs=30, cases=8/8, checks=40/40, writes=0, source_and_evidence=preserved
registration_recovery: obs=33, cases=8/8, checks=40/40, writes=0, source_and_evidence=preserved
same_dll_sha256=6d887cf3a6d33199e06c68ba51b2c0b4f341f1ce0cf8cff23695f9964162e7e6
fault_mode=self_TerminateProcess_77_not_power_loss; sampled_processes=absent; dll_exclusive_read=passed; dll_overwrite=unverified
postcheck: hosts=32, matching_processes=0, matching_event1000=0_in_recorded_window
```

## 2026-11-29 更新：实际覆盖复核

后续执行真正 copy2 覆盖：OBS 30 成功，OBS 33 仍返回 WinError 32，失败后内容哈希未变。原占用状态由“未验证”更新为“仍存在”，本矩阵无新增残留的结论仅限本轮进程，不代表清除了历史占用。详见[覆盖复核](34-p4-actual-dll-overwrite-result.md)。
