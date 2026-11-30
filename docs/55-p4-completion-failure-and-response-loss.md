# P4 新完成记录写入失败与完成响应丢失

日期：2026-11-30。本轮补 CR06/CR11 的新服务入口证据；正式验收仍未签收，P4 整体未通过。界面效果图保持设计预览，没有作为本轮产品实现规格。

## 修改原因与行为

检查发现原 confirm 直接创建最终 completion.json。写入/flush 失败后，文件可能已经具有完整可解析内容，查询容易误把它当作完成记录。因此本轮改成：唯一临时文件 → 写入/flush/fsync → 关闭并复核 → 通过同目录硬链接排他发布 completion.json。已有冲突记录不覆盖，查询忽略临时文件。此发布方式只在当前 NTFS 实验环境验证，不承诺其他文件系统或断电耐久性。

写入失败返回 outcome=unknown、execution_status=accepted、persistence_status=unknown，保留结果 revision/hash，reason=completion_record_unavailable。参数已经执行这一事实不被抹掉，不自动补偿或重新执行恢复。

发布前进程退出，即使临时文件已完整关闭，也不能作为正式完成记录。发布后、响应返回前进程退出，新的控制进程通过受保护登记加载 ticket，并进行新的 OBS 重启查询；全部保存证据吻合后可报告 committed。确认响应丢失不会触发第二次 confirm 或恢复提交。任何情况 write_gate 都为 blocked。

故障注入仅是可信测试回调，不在请求 JSON 中暴露；没有新增正式 IPC 或权限入口。

## 双端实际验证

OBS 30.0.0、33.0.3 各 8 个场景、4 次控制进程退出、9 次实际 OBS 重启查询。总计 16 场景、8 次辅助进程中断、18 次查询。每端包含一次起始观察和每个故障场景后一次新观察，不复用旧响应充当新查询。

| 场景 | 注入方式 | 后续只读查询 |
|---|---|---|
| 创建前失败 | 回调抛 OSError | unknown，保留 accepted |
| 写入前半段后失败 | 回调抛 OSError | unknown，保留 accepted |
| 完整关闭、尚未发布时失败 | 回调抛 OSError | unknown，保留 accepted |
| 正式记录位置被目录占用 | 真实文件系统冲突 | unknown，保留 accepted |
| 临时文件写入前半段后退出 | 辅助进程 os._exit(77) | unknown，不认领临时文件 |
| 临时文件完整关闭后退出 | 辅助进程 os._exit(77) | unknown，不认领临时文件 |
| 正式发布后、清理临时链接前退出 | 辅助进程 os._exit(77) | committed，进程重启读取范围 |
| 发布完成、响应序列化前退出 | 辅助进程 os._exit(77) | committed，进程重启读取范围 |

8 个故障中的三个 OSError 是精确位置的模拟写入失败，不是实测磁盘耗尽或 ACL 拒绝。目录占位是实际文件系统错误。四种退出都发生在本次确认辅助进程内，不终止 OBS 或其他进程；stdout 为空，确实没有收到确认响应。生产通信中的丢包/断线尚未实现或验证。

各场景只有 bootstrap、enroll、confirm、inspect 四个控制进程阶段。故障后不再次 confirm，不提交恢复动作；OBS 请求批次全部为 query，日志无 tx_applied，完整 sources 与基线一致。只读检查前后登记、资源、工作/保护点及完成记录目录清单与摘要不变。原始基线证据和其他测试场景不变。

测试运行器会明确重置未运行的私有活动 fixture，这只是测试准备，不是恢复服务自动回滚。当前状态 revision 3 的场景被核对；不扩展成历史 committed 或在途多控制端证明。

## 单元测试和回归

服务测试从 11 组增加到 15 组，新增写入失败、真实文件路径冲突、完整临时文件不能算发布、响应丢失后只查询。原冲突不可覆盖、确认幂等、缺证据不放行、关联与隐私等回归通过。受保护登记 9 组、响应编解码 9 组测试通过。

本轮只改 Python 服务、测试及文档，没有改 C 或重建/部署 DLL。实际查询复用前轮已部署的隔离探针，不操作客户 OBS，不提交。

## 命令和输出

在新仓库根目录运行，completion1 是已存在的本轮证据名，再次运行换新名字。需要之前 recoveryBase1 成功恢复基线。

```powershell
python -B tools/test_restore_recovery_service.py
python -B tools/test_protected_restore_catalog.py
python -B tools/test_command_result_codec.py
python -B tools/run_completion_boundary_probe.py --version 30 --run completion1
python -B tools/run_completion_boundary_probe.py --version 33 --run completion1
python -B tools/verify_completion_boundary_evidence.py --run completion1
python -B tools/verify_p4_evidence_status.py --matrix review/p4-evidence-status-completion-boundaries-2026-11-30.csv
```

输出原文（省略逐项测试名与场景明细）：

```text
Ran 15 tests in 0.255s

OK
Ran 9 tests in 0.184s

OK
Ran 9 tests in 0.007s

OK
negative_response_variants=27
completion_boundary_summary: obs=30, cases=8, controller_crashes=4, obs_queries=9, query_updates=0, restore_replays=0
completion_boundary_summary: obs=33, cases=8, controller_crashes=4, obs_queries=9, query_updates=0, restore_replays=0
completion_boundary_evidence: obs=30, cases=8, controller_crashes=4, obs_queries=9, unpublished=unknown, published_response_lost=committed, gate=blocked
completion_boundary_evidence: obs=33, cases=8, controller_crashes=4, obs_queries=9, unpublished=unknown, published_response_lost=committed, gate=blocked
scope=isolated_current_state_service_and_NTFS_publish; production_transport_disk_full_power_loss_and_concurrent_writers=unverified
```

私有证据位于 `review/runtime-private/completion-boundary-{30,33}-completion1/`：各新 OBS 查询、场景快照、辅助进程输出/退出码、受保护登记、临时及正式记录和文件摘要。临时文件保留为故障证据，没有自动认领或删除扫描。

## 验收矩阵与下一步

新快照为[完成边界后的证据状态](../review/p4-evidence-status-completion-boundaries-2026-11-30.csv)，原矩阵保留。CR06 不再只有旧探针/工作快照失败证据，CR11 有新服务完成响应丢失后的只读恢复证据；两者仍只限隔离服务，正式验收维持 planned，不能据此声称生产协议已完成。

下一步定义正式控制通信的最小切片及会话权限边界，再做隔离连接验证：连接/重连先只读，先协商与绑定，不继承测试会话许可，也不从 committed 推导可写。GPU 调色、预览、真实链路、历史 committed、多控制端、跨账号、防回滚和断电边界继续保留。

## 2026-11-30 更新：通信主链路起步

已形成实验只读会话契约并运行独立进程管道验证，见[只读通信切片](56-p4-control-session-readonly-contract.md)。只使用录制观察，尚未接真实 OBS 或生产权限，不改变本页正式验收边界。
