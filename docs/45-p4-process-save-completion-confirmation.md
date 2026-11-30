# 2026-11-29：进程重启范围的保存完成确认

## 结果与保证边界

新增恢复保存确认层，将底层运行时 accepted 与保存并回读验证后的 committed 分开。OBS 30.0.0 / 33.0.3 各通过 9 场景、235 项检查，双端合计 470 项；每场景两次独立查询重连，参数更新均为零。每端检查数含已有恢复门禁 115 项（查询 90、非中断提交 25），不是 235 个独立新场景。

已验证：报告 committed 后立刻自进程中断，重启仍读取 revision=3、正确回执和工作点；完成记录已保存但结果尚未报告时中断，可只读查回结果，不重放。保存前中断、完成记录写入失败或回读不可用时不报告 committed。成功之后证据被离线破坏，重连拒绝沿用原完成信息。

这是一套只用于 no-render 恢复原型的确认接口，不是已接入生产 IPC 或所有命令入口的事务管理器。**只覆盖进程中断/重启与文件回读；不证明断电刷盘、渲染线程原子性或磁盘硬件耐久性。** P4 整体仍未通过。

## 确认流程

1. 底层 explicit_restore 仍返回运行时接受结果，不将其重命名为持久成功。确认层先记录 accepted_pending_persistence，并立即关闭测试就绪、阻止后续命令。
2. 请求 OBS 前端保存，异步观察实际集合文件；不用“调用 save 返回了”或“定时器到了”当作保存成功。
3. 解析保存文件，核对上下文元数据、目标源 UUID 恰好命中一个、当前测试产品状态有效且 a/b、revision、state_hash 与实时状态一致。再核对 restore1 的请求摘要、结果 revision 与结果摘要。
4. 同时核对意图、目标、保护点和工作点，须构成 completed_unconfirmed 的完整恢复证据。
5. 追加并回读完成记录，记录 command_id、上下文/源、revision、状态/请求摘要及意图/保护/工作点哈希；再次确认实际保存文件和实时状态一致，才报告 committed。
6. 查询只做对账和结果读取，不新建完成记录、不补工作点、不重放命令；即使查询成功也不自动开放下一笔写入。

committed_unconfirmed 中 committed 指本轮保存确认，unconfirmed 指结果未自动批准、写入门禁未自动解除；不是“保存是否完成仍未知”。新记录字段 scope 明确为 process_restart_readback_not_power_loss，不含整集合配置、原始视频或无关测试标记。

## 九个场景

| 场景 | 首轮是否报告 committed | 重连结果 |
|---|---|---|
| 正常保存确认 | 是 | committed_unconfirmed |
| 内存已接受、请求保存前中断 | 否 | restore_incomplete_or_divergent；载入旧 revision=2 |
| 保存/回读已验证、完成记录前中断 | 否 | saved_no_completion_record |
| 完成记录已写、报告前中断 | 否 | committed_unconfirmed，可查回已有结果 |
| committed 报告后立即中断 | 是 | committed_unconfirmed，revision=3 与回执保持 |
| 完成记录路径不可写 | 否 | saved_no_completion_record，保持已接受状态 |
| 保存文件回读不可用 | 否 | disk_live_mismatch，保持禁止写入 |
| 正常完成后破坏完成记录 | 破坏前是 | invalid_completion_record，不再信任原完成信息 |
| 正常完成后破坏工作点 | 破坏前是 | restore_incomplete_or_divergent |

故障采用新建宿主内部 TerminateProcess(77)，不终止外部 OBS。回读不可用用指定观察文件缺失模拟，不是磁盘满、权限错误或真实保存失败的测试，不能混称。本轮实验最多进行 20 次、间隔 100ms 的保存观察；它不是生产超时阈值。无法确认时返回 persistence_unknown，不能凭超时推断 OBS 未改变。

完成记录保存失败返回 completion_record_failed；状态可能已在 OBS 保存，此时只缺完成记录，不自动回滚，也不凭“没有完成记录”认定从未执行。query 无论成功或未知都保持禁止新命令，错误恢复的缓存 ready 标志不能绕过实验 faulted 门禁。

## 对上一轮缺口的影响

保存前中断仍可能丢失尚未保存的运行时更新。现在这类结果只会停留在 pending/unknown，不会被新确认层报告为 committed。没有声称已使底层 tx_command 的所有内部回执具有持久性，也没有自动从日志恢复旧值。

本轮解决的是“何时有证据可以报告进程重启范围的完成”，不是将未完成操作变成必然提交。旧接口若被未来客户端误当作 committed 使用，依然不安全；生产接入时必须统一区分这两种结果。

## 构建、部署与验收

新增 prototype_persistence_confirm.inc，在只读保存观察中使用 OBS 30 公共数据数组 API 读取持久源列表。由前端探针加载到两套便携宿主，客户插件目录未改。

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_persistence_confirm_probe.py --version 30 --run r1 --case all
python -B tools/run_persistence_confirm_probe.py --version 33 --run r1 --case all
python -B tools/verify_persistence_confirm_evidence.py --run r1
```

复跑宿主须更换标签；最后一条可直接只读验收。最终 DLL SHA256：

```text
F7361AFDBBA53C22E25F05007F7CD3BB83013743991ED8D0BDF404AF6954EC8D
```

原始汇总输出：

```text
persistence_summary: obs=30, cases=9, checks=235, query_updates=0
persistence_summary: obs=33, cases=9, checks=235, query_updates=0
persistence_evidence: obs=30, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
persistence_evidence: obs=33, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
same_dll_sha256=f7361afdbba53c22e25f05007f7cd3bb83013743991ed8d0bdf404af6954ec8d
confirmation_scope=OBS_file_and_receipt_readback_plus_completion_record; power_loss_durability=unverified
```

no_false_committed 仅指上述场景和检查点，不能泛化为所有竞态/故障下都不可能误报。

证据位于忽略目录 review/runtime-private/persistence-{30/33}-r1-{场景}/：before.json、loaded-before-query.json、target/protection/work/intent/completion.json（按场景可能缺失或损坏）、begin/query1/query2.tsv、备份及 result.json。每端另有 all-summary.json；首次单成功场景 first1 独立保留，不计入完整矩阵数字。运行器核对其他源/settings、原命令历史和已有集合不变，两次查询既不更新参数也不重写证据。

## 回归

新 DLL 上原显式恢复每端 40 项通过：

```powershell
python -B tools/run_explicit_restore_probe.py --version 30 --run r3
python -B tools/run_explicit_restore_probe.py --version 33 --run r3
python -B tools/verify_explicit_restore_evidence.py --run r3
```

没有把底层原型回归通过等同于旧接口自动获得新的 committed 语义。更早的完整登记/中断矩阵未在新 DLL 重跑，原结果仍按各自哈希保留。

## 下一步

将确认路径与完整 installation/context/source/filter 身份元组对齐，防止对错滤镜或复制实例报告保存完成；再统一命令结果入口的 pending/committed/unknown 语义。真实产品滤镜、权限、严格类型/资源兼容、并发和断电耐久性仍需各自验证，不能据本轮直接部署到现场。

本轮客户 OBS 未操作，未提交、未推送，冻结契约未改。
