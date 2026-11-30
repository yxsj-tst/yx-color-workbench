# 2026-11-29：恢复中断后的跨重启对账

## 结论：门禁成立，持久提交缺口仍在

同一新 DLL 在 OBS 30.0.0 / 33.0.3 各通过 8 类场景、176 项检查，共 352 项。每个场景在中断后启动两次独立对账宿主，均没有参数更新；原加载状态及目标、恢复点、意图、工作确认点证据保持不变。每端 176 项含复用恢复门禁 80 项（8 场景 × 2 次 × 5 项），不能算作 176 个独立新场景。

同时在两端确认了未修复的持久性缺口：tx_command 已读回 revision=3 并记录 tx_applied，但在前端保存前 TerminateProcess 中断，重新载入仍为 a=33/b=44、revision=2，且无 restore1 回执。当前内部回执只说明运行时接受，不代表可跨进程中断的持久提交；不能宣称 revision 跨此类崩溃仍单调。

当前对账对此保持禁止写入，没有自动补做恢复或回滚；这只防止进一步错误，不修复已接受状态未落盘的问题。P4 仍未通过。

## 新增机制

显式恢复在保护点验证后、参数提交前，先持久保存一份不可原地覆盖的实验意图：schema、上下文、源 UUID、command_id、base revision、目标文件哈希和保护点哈希。读取已有意图时须与当前请求吻合；缺失/损坏时拒绝按旧回执继续。

重连从意图、目标、恢复点及当前 OBS 产品状态和回执重新推导状态；不依赖上一次进程的 tx_faulted。先将 tx_ready=false、tx_faulted=true 和恢复门禁关闭，只有确认完整记录后才清除实验 faulted，但仍不自动就绪。未完成、分歧或坏证据下，即使强行设置缓存 ready，也被 faulted 拒绝。

这是显式启动的隔离恢复对账入口，不是已经接入生产插件全部启动/命令入口的全局扫描器。完整安装/滤镜身份、生产认证、渲染并发和断电安全仍未实现。

## 八类场景

| 场景/中断点 | 重载观察 | 分类 |
|---|---|---|
| restore_protected：保护点验证后、意图前 | revision=2，无意图 | protection_without_intent |
| restore_intent：意图写完、提交前 | revision=2，无回执 | pre_state_no_durable_ack |
| restore_accepted_unsaved：运行时提交后、保存前 | 日志已 tx_applied；重载 revision=2，无回执 | pre_state_no_durable_ack |
| restore_accepted_saved：保存后、工作点前 | revision=3，有正确回执，无工作点 | applied_missing_work_checkpoint |
| restore_work_saved：工作点与集合均保存后 | revision=3，有回执和有效工作点 | completed_unconfirmed |
| 已保存提交后破坏意图 | revision=3，意图无法解析 | invalid_intent |
| 已保存提交后破坏保护点 | revision=3，保护点摘要/结构不符 | invalid_protection |
| 完整保存后破坏工作点 | revision=3，有回执，工作点不可信 | invalid_work_checkpoint |

pre_state_no_durable_ack **不表示命令从未执行**。前两种有意图区分不了“未执行”和“执行后未保存”，均需保持未知/禁止自动重试。不能仅看旧 revision 就当成失败后安全重发。

applied_missing_work_checkpoint 表示匹配的请求/结果回执及实时参数已对账，但本地工作上下文不完整；不能自动放行后续调色。completed_unconfirmed 也不批准画面或生成交付备份。

代码另有 invalid_target、invalid_live_state、state_evidence_divergence 分类，本轮未专门构造这三项，不列为已测通过。

## 中断注入与限制

仅在新建隔离宿主内自进程 TerminateProcess(77)，不终止其他 OBS。保存后节点请求前端保存，再用实验定时器延后注入；运行器另外检查实际磁盘参数、revision 和回执，只有确实保存才计入对应节点。750ms 不是生产保存确认机制。

每轮中断日志必须有指定 fault_injection、无正常 module_unload，并核对 tx_applied 次数。随后两次对账退出码均为 0、正常卸载、更新计数 0；每次检查原源数组与所有原证据哈希。坏证据在宿主退出后备份原件再离线破坏，对账不得擅自修复。

这些是完成步骤后的进程中断，不证明写入中途断电、文件缓存刷盘、文件原子替换、并发或网络响应丢失安全。恢复点与意图存在不意味着事务已提交。工作点损坏也不授权自动回滚直播状态。

## 实际命令和原始输出

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_restore_reconcile_probe.py --version 30 --run r1
python -B tools/run_restore_reconcile_probe.py --version 33 --run r1
python -B tools/verify_restore_reconcile_evidence.py --run r1
```

重跑宿主须换新标签；最后一条可直接只读复核。运行器使用此前 restore-{版本}-r1 的离线夹具模板，给每场景分配全新上下文，未修改原证据或客户集合。

```text
restore_reconcile_summary: obs=30, cases=8, checks=176, reconcile_updates=0
restore_reconcile_summary: obs=33, cases=8, checks=176, reconcile_updates=0
restore_reconcile_evidence: obs=30, cases=8/8, checks=176/176, repeated_reconnects=2_per_case, reconcile_updates=0
durability_gap: obs=30, runtime_accept_before_save=True, loaded_revision=2, durable_receipt=False, recovery_write_latch=blocked
restore_reconcile_evidence: obs=33, cases=8/8, checks=176/176, repeated_reconnects=2_per_case, reconcile_updates=0
durability_gap: obs=33, runtime_accept_before_save=True, loaded_revision=2, durable_receipt=False, recovery_write_latch=blocked
same_dll_sha256=a223c69e025dd08914b486d01ffcfeea7999309d15e2437e6823190a2bdb880f
durable_commit_acknowledgement=not_implemented; classification_does_not_prove_never_executed
```

最终构建并部署的 DLL SHA256 为上述 a223...880f。完整证据位于忽略目录 review/runtime-private/restore-reconcile-{30/33}-r1-{场景}/，含 before.json、loaded-before-reconcile.json、interrupted/reconcile1/reconcile2.tsv、各项证据与哈希、result.json；每端还有 summary.json。

## 回归

新 DLL 上显式恢复两端各 40 项回归通过，意图文件作为新必需记录由运行器为正常/降级夹具分别提供。没有改写旧 r1 证据。

```powershell
python -B tools/run_explicit_restore_probe.py --version 30 --run r2
python -B tools/run_explicit_restore_probe.py --version 33 --run r2
python -B tools/verify_explicit_restore_evidence.py --run r2
```

```text
restore_evidence: obs=30, checks=40/40, normal_restore_updates=1, retry_updates=0, revision=2_to_3, postcommit_failure=preserve_live_and_block
restore_evidence: obs=33, checks=40/40, normal_restore_updates=1, retry_updates=0, revision=2_to_3, postcommit_failure=preserve_live_and_block
same_dll_sha256=a223c69e025dd08914b486d01ffcfeea7999309d15e2437e6823190a2bdb880f
scope=no_render_serialized_restore; crash_durability_renderer_atomicity_and_persistent_degraded_recovery=unverified
```

回归脚本末行的未验证范围是生产持久恢复的总体保证，不否认本轮指定节点重复重连的门禁证据。未在新 DLL 重跑全部更早的登记/命令矩阵，历史结果保留原哈希。

## 下一步

优先建立持久化完成确认：区分运行时 accepted 与经 OBS 实际保存并回读验证的 committed；结果未知时阻止后续写入和自动重试。只有确认参数、revision、回执与必要工作记录一致，才允许报告持久完成。跨断电的耐久性仍需独立策略和证据，不能用读到文件代替刷盘证明。该工作不能通过改日志名称或降低验收线关闭。

客户 OBS PID 30748 未操作，结束时只见该客户 OBS。未提交、未推送，冻结契约未改。

## 2026-11-29 更新：新增独立保存确认层

已验证参数/回执与工作记录实际保存回读一致后才报告 committed，报告后进程中断仍可查回，完成记录失败和回读不可用不误报成功，见[保存确认结果](45-p4-process-save-completion-confirmation.md)。保存前未完成的运行时更新仍可能丢失，只标记 pending/unknown；未将旧 tx_command 内部回执自动升级为持久提交，也不声称断电耐久性已实现。
