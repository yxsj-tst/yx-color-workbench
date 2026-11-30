# 2026-11-29：完整身份真实滤镜的故障矩阵复验

## 结果

在真实 SDK 测试滤镜和安装/上下文/源/实例完整身份模式下，OBS 30.0.0 / 33.0.3 分别通过：

| 矩阵 | 每端场景 | 每端检查 | 双端结果 |
|---|---:|---:|---|
| 恢复中断及两次重连对账 | 8 | 176 | 对账零参数更新 |
| 保存确认故障及两次结果查询 | 9 | 235 | 查询零参数更新，指定场景未误报 committed |

双端共 34 个矩阵场景、822 项检查，包含既有恢复门禁检查 390 项；夹具规范化的准备检查另行记录，不计入上述数字。初次失败的部分 full1 证据不计为矩阵通过。

这些结果将文档 44/45 的场景迁移到了真实测试滤镜完整身份路径。P4 仍未通过：生产认证、安装生命周期、并发、严格资源/类型兼容、渲染和断电耐久性尚未验证。

## 首轮序列化差异及处理

第一次 OBS 30 full1 的 protected 场景，在首次正常重连退出后源数组严格比较失败。核对实际差异仅为 OBS 对手工新建滤镜补充 flags、hotkeys、private_settings、prev_ver 等序列化元数据；滤镜实例 ID、产品 settings、参数、revision 和回执未变。原失败日志、加载前文件和 normalization-delta.json 均保留在 restore-reconcile-30-full1-protected/。

修正的是夹具准备：每个完整身份场景先启动一次隔离宿主，只执行原有 5 项只读恢复门禁检查并正常保存退出；核对滤镜产品 settings、父源 settings 及上下文不变，把 OBS 实际保存结果记录为 normalized-before.json。随后才注入中断。后续仍严格比较整个源数组，不剔除差异字段，不改变参数不变或证据哈希判据。

原始诊断输出：

```text
first_failure_delta=OBS_added_filter_serialization_metadata; product_state_unchanged=True
```

## 中断与对账覆盖

完整身份模式继续覆盖保护点后、意图后、运行时接受但未保存、已保存但工作点未写、全部保存五个中断点，以及意图/保护点/工作点损坏三项。每个场景重启两次，重新读取真实滤镜状态和证据，保持未确认，未知/损坏场景不能被缓存 ready 绕过。

保存前更新丢失的边界仍在：tx_applied 日志证明运行时已读回接受，但重载可返回 revision=2 且没有持久回执。状态只能标记为未持久确认/未知；禁止凭旧状态自动重试，也不能宣称命令从未执行。这是既有内部 accepted 的边界，不是新确认层误报 committed。

## 保存确认覆盖

完整身份模式重跑正常确认、保存前中断、保存验证后/完成记录前中断、完成记录后/报告前中断、报告 committed 后中断、完成记录路径失败、观察文件不可用、完成记录损坏和工作点损坏九项。

committed 后中断可以查回相同结果而不重放；缺少完成记录时查询不自动补建；证据损坏时拒绝原完成信息。坏记录/工作点的场景在正常完成后才离线破坏，因此最初报告成功本身不属误报。观察文件缺失是测试注入，不是磁盘满或刷盘故障模拟。

本轮没有改变完成确认算法，只让运行器和离线校验支持真实滤镜容器、完整身份、准备保存和严格证据核对。

## 实际命令与 DLL

```powershell
python -B tools/run_restore_reconcile_probe.py --version 30 --run full2 --full-identity
python -B tools/run_restore_reconcile_probe.py --version 33 --run full2 --full-identity
python -B tools/run_persistence_confirm_probe.py --version 30 --run full2 --case all --full-identity
python -B tools/run_persistence_confirm_probe.py --version 33 --run full2 --case all --full-identity
```

复跑须使用新标签。本轮仅调整 Python 运行器与校验器，复用已构建 DLL；核对源 DLL 与两端部署文件的 SHA256 三者相同，实际宿主加载结果也保持同一哈希：

```text
C4016F6DDC45CD656ECB4C52DF4F42FDD04D0BB51CA28249352277EEEE919036
```

可直接粘贴的只读验收：

```powershell
python -B tools/verify_restore_reconcile_evidence.py --run full2 --full-identity
python -B tools/verify_persistence_confirm_evidence.py --run full2 --full-identity
```

实际输出原文：

```text
restore_reconcile_evidence: obs=30, cases=8/8, checks=176/176, repeated_reconnects=2_per_case, reconcile_updates=0
durability_gap: obs=30, runtime_accept_before_save=True, loaded_revision=2, durable_receipt=False, recovery_write_latch=blocked
restore_reconcile_evidence: obs=33, cases=8/8, checks=176/176, repeated_reconnects=2_per_case, reconcile_updates=0
durability_gap: obs=33, runtime_accept_before_save=True, loaded_revision=2, durable_receipt=False, recovery_write_latch=blocked
same_dll_sha256=c4016f6ddc45cd656ecb4c52df4f42fdd04d0bb51ca28249352277eeee919036
restore_reconciler_emits_no_commit_ack; classification_does_not_prove_never_executed
identity_scope=installation/context/source/filter; state_container=SDK_filter_settings
persistence_evidence: obs=30, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
persistence_evidence: obs=33, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
same_dll_sha256=c4016f6ddc45cd656ecb4c52df4f42fdd04d0bb51ca28249352277eeee919036
confirmation_scope=OBS_file_and_receipt_readback_plus_completion_record; power_loss_durability=unverified
identity_scope=installation/context/source/filter; state_container=SDK_filter_settings
```

no_false_committed 只指所列场景和观察节点，不是对所有竞态/故障的普遍证明。对账器旧输出中的“durable_commit_acknowledgement=not_implemented”已改成准确的作用域描述：对账器本身不发送完成回执，独立保存确认层负责该结果。历史文档中的原始输出保持原文。

## 证据位置与限制

忽略目录 review/runtime-private/ 下：

- restore-reconcile-{30/33}-full2-{场景}/：原夹具、normalized-before.json、warmup/interrupted/reconcile1/reconcile2.tsv、目标/保护/工作/意图文件、result.json。
- persistence-{30/33}-full2-{场景}/：原夹具、规范化基线、warmup/begin/query1/query2.tsv、完成记录及故障注入备份、result.json。
- 每端各矩阵汇总 JSON，及 full2-final-processes.json。

离线校验额外检查请求四元组、实际保存的滤镜 ID、滤镜内 revision、准备阶段产品状态不变。运行器逐轮检查其他集合 JSON 主文件、上下文和原证据保持。查询允许 OBS 正常退出时保存自己的文件，不将“无参数命令”扩大为整个宿主零磁盘写入。

文件定位仍由隔离配置提供，尚非生产可信定位/权限入口；目录外副本、恶意文件替换、并发移除/重建、断电刷盘和实际像素输出未验证。固定实验定时器只安排观察，保存成功仍由实际内容检查判定。

## 下一步

统一请求/响应结果模型，把完整身份、command_id、runtime accepted、保存确认 committed、unknown 及当前 revision/hash 分清，避免调用端误把旧内部回执当作可继续调色的持久成功。先形成版本化接口与验收表，再接入命令入口；不直接开放客户恢复或现场安装。

本轮只运行隔离宿主，未启动、关闭或改写客户 OBS。结束时 OBS 进程数为 0，无测试宿主残留。未提交、未推送，冻结契约未改。
