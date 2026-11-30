# P4 资源恢复的只读重连对账与保存确认

日期：2026-11-30。完成实验服务层的恢复证据核对，使用新资源请求摘要与实际 OBS 重启观察。P4 整体仍未通过，不代表产品恢复能力已交付。

## 本轮实现

`restore_recovery_service.py` 新增由可信服务生成的恢复 ticket，包含原始严格请求、注册资源映射及服务端证据路径。调用侧必须持有 ticket 的预期摘要，不能扫描目录后自动认领资源；ticket 丢失、内容变化或关联不符时只报告未知。该摘要由测试会话保留，尚无生产持久化信任库或认证机制。

只读 inspect 核对严格查询响应的 request_id、command_id、完整绑定和请求摘要，随后核对目标/保护点摘要与语义、intent 的新请求摘要及完整身份、工作快照、场景中唯一源/滤镜的状态和回执。保护点 revision 必须等于原 base；工作结果必须等于目标，且 revision 为 base+1。当前观察、保存状态、工作快照和原执行结果须一致。

只有已有完成记录与全部证据相符，且可信测试调用侧已验证 OBS 独立进程重启读取，inspect 才报告 committed，范围为 process_restart_readback。结果始终 write_gate=blocked，不授予写权限或画面审定。

完成记录由独立 confirm 服务操作创建，需要可信会话许可和重启来源证明；二者不从请求 JSON 获取。查询不调用 confirm，不创建/修复/覆盖任何证据。完成记录仅首次排他创建；内容冲突拒绝覆盖。写入中断造成的残缺记录保持未知，不声称断电耐久性。

有运行时回执但缺少完整恢复证据时，保留 execution_status=accepted、已知 result，outcome=unknown。没有保存回执时 execution_status=unknown，不能从缺失推断“从未执行”，也不补发命令。历史 result 与较新 observed 分开保留；本轮保守地拒绝将这种历史结果升级为 committed。

## 验证范围与数量

11 组服务层合成测试通过，覆盖查询只读、显式确认及幂等、许可/重启来源要求、登记丢失/变化、各证据缺失、完成记录冲突、保存/观察不一致、多滤镜歧义、无回执、错误响应关联、外国身份查询隐私、历史结果与新观察分离。资源 8 组、请求 16 组和响应 9 组回归测试通过。

OBS 30.0.0 和 33.0.3 各使用新恢复入口生成一次成功基线，再运行以下验证：

| 类型 | 每端数量 | 结论 |
|---|---:|---|
| 实际 OBS 重启查询 | 3 | 保存成功基线一次、两种中断后各一次；参数更新均为 0 |
| 实际自进程中断 | 2 | restore_intent 与 restore_accepted_unsaved，退出码由运行器核对为 77 |
| 保存证据检查 | 10 | 基于每端同一个新的基线重启观察，注入证据缺失/变化；不是 10 次独立 OBS 观察 |

10 项证据检查为：完整证据、有保存但无完成记录、ticket 丢失、ticket 变化、目标缺失、保护点缺失、intent 缺失、工作快照缺失、完成记录变化、保存状态不一致。最后一项使用隔离证据副本，不更改实际活动测试场景。

完整证据经显式 confirm 后报告 committed；其余均 unknown，保留已知执行结果。每次 inspect 前后核对证据目录清单及文件摘要不变。实际中断后查询均观察到旧 revision 2、无本次回执，报告 unknown/unknown，不误报 rejected 或 committed。

unsaved 中断的私有执行日志能看到一次参数更新，但它没有保存到重启状态。服务不拿这份诊断日志替代客户端可核验的持久执行证据。intent 中断没有参数更新。两者均没有自动重放或回滚。

运行器会显式重置可丢弃活动 fixture，避免复制出重复上下文；这是测试设施动作，不是恢复服务的自动补偿行为。原始基线证据和其他测试场景的摘要核对不变。

## 构建与证据

本轮只新增 Python 服务/验证与文档，没有改动 C/DLL；复用前轮已构建部署的同一探针，不重复构建。实际测试宿主 DLL 摘要：

`5076db289fb10b268ade50173214103f2e34e2c34d566141267c02aa1cfc774c`

最终完整证据名为 recovery2，保留实际读取场景快照及摘要。此前 recovery1 已通过，增加独立复验所需的场景读取快照后重新运行，未覆盖旧目录。

私有证据路径：

- `review/runtime-private/restore-resource-{30,33}-recoveryBase1-success/`：本轮成功恢复基线。
- `review/runtime-private/resource-recovery-{30,33}-recovery2/`：查询批次/响应、场景读取快照、证据故障副本、ticket、完成记录、实际中断日志及汇总。

可在仓库根目录复验。实际运行脚本拒绝覆盖证据目录，重跑请更换 base/run 名称。

```powershell
python -B tools/test_restore_recovery_service.py
python -B tools/test_restore_resource_registry.py
python -B tools/test_command_request_dispatch.py
python -B tools/test_command_result_codec.py
python -B tools/run_restore_resource_probe.py --version 30 --run recoveryBase1 --case success
python -B tools/run_restore_resource_probe.py --version 33 --run recoveryBase1 --case success
python -B tools/run_restore_recovery_probe.py --version 30 --base recoveryBase1 --run recovery2
python -B tools/run_restore_recovery_probe.py --version 33 --base recoveryBase1 --run recovery2
python -B tools/verify_restore_recovery_evidence.py --run recovery2
```

自测输出原文（省略逐项测试名）：

```text
Ran 11 tests in 0.158s

OK
Ran 8 tests in 0.033s

OK
Ran 16 tests in 0.013s

OK
Ran 9 tests in 0.008s

OK
negative_response_variants=27
resource_recovery_summary: obs=30, evidence_fault_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, automatic_replay=0
resource_recovery_summary: obs=33, evidence_fault_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, automatic_replay=0
resource_recovery_evidence: obs=30, proof_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, no_false_committed=True
resource_recovery_evidence: obs=33, proof_checks=10, actual_interruptions=2, restart_queries=3, query_updates=0, no_false_committed=True
same_dll_sha256=5076db289fb10b268ade50173214103f2e34e2c34d566141267c02aa1cfc774c
confirmation_scope=process_restart_readback; production_catalog_auth_power_loss_and_historical_commit=unverified
```

## 仍未关闭的边界

可信 ticket 摘要与重启来源目前由实验调用侧提供，不是生产身份认证、耐久资源目录或控制进程崩溃后的信任恢复。历史 committed、执行中的其他控制端/外部改动、断电耐久性、正式 IPC、客户恢复权限及真实调色尚未验证。18 项正式入口验收仍 planned，不能用上述子集数量替代完整验收。

下一步先收拢 P4 的逐项验收与缺口，再为控制进程退出后的资源登记可信加载建立独立验证；保留只读对账、不自动重放及不自动放行写入的边界。此项完成后再推进正式通信与剩余图形/预览原型。

## 2026-11-30 更新：登记加载实验

已新增当前用户范围的 DPAPI 受保护登记及独立进程加载实验，见[登记与验收缺口](54-p4-catalog-reload-and-evidence-gaps.md)。没有把本页测试会话 pin 直接当作生产密钥；仍不支持防回滚、跨账号/跨机或生产身份认证，加载不授予写权限。

## 2026-11-30 更新：完成记录发布修正

原直接写正式文件的实现已改为临时文件完整关闭/复核后排他发布，新增新服务写入失败和完成响应丢失验证，见[完成边界](55-p4-completion-failure-and-response-loss.md)。上文 11 组测试是历史结果，当前服务测试为 15 组；范围仍限进程重启读取，不宣称断电耐久性。
