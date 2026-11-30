# P4 登记中断恢复与证据对账

日期：2026-11-29。结果：OBS 30.0.0 / 33.0.3 各 8 个场景、40 项恢复检查通过，恢复后的实际写入次数均为 0。OBS 33 部分故障退出进程出现零线程残留和映像占用，退出资源清理仍未通过，P4 Gate 未通过。

## 中断方式与范围

在隔离测试插件内，指定步骤完成后记录 fault_injection 并调用 ExitProcess(77)。这会跳过正常 OBS 前端保存、EXIT 事件和模块卸载；运行器核对退出码 77 和缺失 module_unload，随后重新启动同一个测试集合。

只中断运行器创建的便携测试宿主，不连接、重启或终止客户 OBS。此方法模拟进程突然退出，不模拟断电、存储设备故障或内核崩溃；不能据此承诺物理断电持久性。

## 对账与门禁

登记记录新增 checkpoint_sha256，使用 Windows BCrypt 计算变更前快照的原始文件 SHA256。该哈希用于完整性检查，不是身份认证或签名。

恢复入口先锁定 recovery_pending，并清空绑定/输入确认状态；读取快照、登记记录及 OBS 当前上下文，输出对账分类。即使测试驱动随后故意恢复“已确认”缓存标记，写入入口仍因恢复锁而拒绝命令。恢复不会自动补交登记、回滚、生成新 ID 或改写损坏证据。

本轮实现的是识别状态并保持禁止写入，没有实现人工选择继续提交/回滚的事务执行或 UI。

## 场景矩阵

| 场景 | 实际中断/变更位置 | 两端对账结果 |
|---|---|---|
| checkpoint | 快照复制完成，尚未生成登记记录 | checkpoint_only_no_registration |
| registry | 登记记录落盘，集合仍为旧 ID | registration_pending_collection |
| save_requested | 已请求前端保存但尚未返回事件循环 | 本轮两端均为 registration_pending_collection |
| collection_saved | 确认新 ID 已在集合文件出现 | registration_saved_unconfirmed |
| corrupt_registry | 保存后中断，将登记记录改成无效 JSON | registration_corrupt |
| missing_checkpoint | 保存后中断，将快照移至保留位置 | checkpoint_missing_or_invalid |
| tampered_checkpoint | 保存后中断，为快照追加换行，JSON 仍合法但哈希不同 | checkpoint_integrity_mismatch |
| identity_divergence | 保存后中断，将登记记录的新 ID 改为无关 ID | identity_divergence |

save_requested 的保存是否已经完成必须根据实际文件判断，不能在生产中固定假设“请求后一定未落盘”。本轮观察到未落盘，因此归为 pending；运行器也能识别请求阶段已完成提交的情况。

每个恢复场景检查五项：启动保持未确认；第一次写入被拒绝；源测试值不变；旧 ready 缓存无法绕过恢复锁；第二次尝试后值仍不变。运行器另外核对完整 sources 内容、上下文 ID、快照/登记文件及全部既有集合文件的前后哈希。

缺失、损坏场景保留了原证据副本，例如 registration-before-tamper.json、checkpoint-held.json、checkpoint-before-tamper.json，便于复核。本轮没有删除现场数据。

## 执行命令与输出

```powershell
./tools/build_frontend_probe.ps1
python -B tools/run_registration_recovery_probe.py --version 30 --run matrix1 --case all
python -B tools/run_registration_recovery_probe.py --version 33 --run matrix2 --case all
python -B tools/verify_registration_recovery_evidence.py
```

matrix1 / matrix2 已保留，重新执行应使用新的字母/数字标签。运行器拒绝覆盖已有证据目录。

只读复核输出原文：

```text
registration_recovery: obs=30, cases=8/8, checks=40/40, writes=0, source_and_evidence=preserved
registration_recovery: obs=33, cases=8/8, checks=40/40, writes=0, source_and_evidence=preserved
same_dll_sha256=b717348bfdb54dd5eec40f9960888950c9167f8b56e59a3700188091fc455a3f
fault_mode=process_exit_77_not_power_loss; obs33_exit_resource_cleanup=unresolved
```

两个矩阵使用相同 DLL。完整证据位于已忽略目录：

- recovery-30-matrix1-all-summary.json，SHA256 `829ee180455f031cef6960a3379b387390139b95b1f0f6ec0fe37a1a3dc205a3`。
- recovery-33-matrix2-all-summary.json，SHA256 `ea005cc611537932e0ee71719130010b568c068b53c16b38f962c6b05d947166`。
- 每个 recovery-{版本}-{标签}-{场景} 目录保存 interrupted.tsv、recovery.tsv、collection-before-recovery.json、相关快照/登记文件和 result.json。

## 回归与未通过项

新 DLL 的正常登记门禁流程也已重跑：gate-30-r3 / gate-33-r3 各 16 项通过，仅显式确认后的一次测试写入生效，随后复制冲突继续拒绝下一次写入。既有 GUI 复制/导入证据和 P3 跨契约校验保持通过。

OBS 33 的 matrix1 在首个场景后覆盖相同 DLL 时遇到 WinError 32，整组运行未完成，保留其部分证据，不计为完整矩阵通过。运行器修正为哈希相同时不重复复制 DLL，matrix2 完成全部八项；这只是避免不必要的覆盖，不代表退出资源问题已解决。

故障测试后观察到 OBS 33 零线程进程对象（当时 PID 37920、4444、24888、40244）和映像占用。仅对已核对为指定便携路径且零线程的测试对象请求清理，不触碰客户进程。此现象的根因未确定，不能声称所有故障宿主资源已完整释放。恢复宿主均记录正常 EXIT/module_unload，恢复写入安全性与故障退出资源清理分别判定。

客户 OBS PID 30748 保持运行，客户集合和插件目录未修改。未提交、未推送。

## 下一步

优先定位 OBS 33 受控中断后的零线程残留/映像占用，确定是注入方法、测试插件还是宿主退出路径相关，再扩展人工恢复决策与登记事务。并发目录变更、完整滤镜身份、实际调色输出、用户认证、revision 及物理断电仍未验证。

## 2026-11-29 更新：官方 GitHub 核对

已整理[官方 Issue / PR 调研](29-obs-exit-github-issue-research.md)。找到正常退出与 CEF 多实例问题的相似报告及历史修复，但没有找到与本次 ExitProcess(77)、零线程对象和 DLL 占用组合完全对应的确证。退出注入方式本身也存在平台层面的风险；本项根因仍未确定，P4 判定不变。
