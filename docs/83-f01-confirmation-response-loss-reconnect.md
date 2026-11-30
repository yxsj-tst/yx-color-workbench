# F01 第一张：当前管道保存确认响应丢失与只读重连

2026-11-30。状态：有限收口计划中的当前入口 CR11 子集已有双端证据，可进入统一复核；不是正式验收 passed，F01/P4 未整体通过。

## 本轮只做两个场景

保留既有原生 writer、未确认/已确认 reader 正例，随后各启动一个 read_only 原生进程，测试当前真实 Win32 named pipe：

| 场景 | 实际操作 | 客户端拿到的响应体 |
|---|---|---|
| unread_disconnect | 发出确认查询，PeekNamedPipe 看到响应已入管道后直接关闭句柄，不 ReadFile | 0 字节 |
| prefix_disconnect | 发出查询并等待真实响应，只 ReadFile 17 字节；返回 ERROR_MORE_DATA=234 后关闭句柄，丢弃剩余消息 | 不完整 JSON 前缀，17 字节 |

新增 c02_confirmation_loss_client.py、运行器及独立核验器，不改原生 DLL/submit/GPU 或旧客户端。故障不是服务器布尔标志，也不是将服务调用人为改成“失败”：实际管道中已经出现响应，原生日志记录了对应保存确认和 GPU 读回，而客户端没有得到可接受的完整确认。

Peek 只检查排队字节数，不消费响应体。前缀场景实际调用 JSON 解析并确认不能组成有效文档。测试客户端记录 persistence=unknown、blocked、may_replay=false，不从未读/截断响应推断成功。这里不宣称已完成 F02 的通用响应 schema、缺失或矛盾字段验证。

## 同一服务器内的新核实连接

每个故障后关闭旧管道/对端句柄，再建立新连接，重新进行真实内核 PID/创建时间/令牌与服务器身份、DACL 核对。两连接在同一个持续运行的私有 OBS 内，server_incarnation 相同，connection_session_id 不同；没有靠重启服务清空状态来绕过重连问题。

新会话首先发出 query，同一 installation/context/source/product ID、command_id、语义摘要保持不变，request_id 换新。查回 revision=1/value=11 的原结果与匹配的已发布证明，persistence_status=save_confirmed_process_restart、scope=process_restart_readback。原生门禁仍关闭。

之后显式测试原命令重试：只返回原保存结果，不进入新的参数更新；旧 session ID 重放被拒为 stale_session；另一个新命令为 blocked_readonly。查询是自动对账路径，submit 重试是单独的受控幂等负例，不是客户端在丢响应后自动补发写命令。

只读策略在该进程中禁用所有原生测试授权，包括第二个连接；不会因“重连成功”或“已保存确认”重新发放许可。

## 结果与证据

[执行卡](../review/c02-confirmation-loss-acceptance-v0-lab.csv)固定上述两个场景。每端共五个原生进程：一个 writer、两个正常保存/重启 reader、两个带断连重连的 reader；总 update=1，其余进程 update=0。每个丢响应进程有 baseline+5 次请求，共六点读回；加正常正例，每端24点。

每点 first/repeat 完全一致，所有已保存结果的像素与 writer 保存前逐字节相同；CPU 最大 RGB 误差1码值，alpha=0，未改阈值。读进程 update callback 仅初次创建一次，没有隐蔽重放。

独立验证器检查实际管道包、丢失响应排队字节数、应用读取字节数、ERROR_MORE_DATA/前缀不可解析、客户端未知状态、原生端五个请求的真实 reason/update 日志、disconnect 事件、新旧会话 UUID、内核对端登记、重新查询的不同 request_id 与相同目标/hash、保存证明与结果、像素、源码/运行库/所有证据哈希。已有集合 SHA256 不变，进程正常退出。

原生实现继续使用 d60a89071e963531fe2e79e5821aaec8c629fe708df783689110c2c375c45eff。最终证据 review/runtime-private/c02-confirmation-loss-{30,33}-loss1/result.json。

## 验收命令与原始输出

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
# 复用已构建的 c02-saved-command-gpu.dll
python -B tools/run_c02_confirmation_loss_probe.py --version 30 --run loss1
python -B tools/run_c02_confirmation_loss_probe.py --version 33 --run loss1
python -B tools/verify_c02_confirmation_loss_evidence.py --run loss1
python -B tools/verify_c02_saved_command_evidence.py --run save3
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

loss1 已保留，新运行换未用标签，verify 使用对应标签。只读核验不启动 OBS。若重新构建 DLL，其哈希变化后须生成对应新证据。

```text
confirmation_loss_run: obs=30, loss_cases=2, native_processes=5, actual_updates=1, reader_updates=0, recovered_confirmation=True, gate_blocked=True, normal_exits=5
confirmation_loss_run: obs=33, loss_cases=2, native_processes=5, actual_updates=1, reader_updates=0, recovered_confirmation=True, gate_blocked=True, normal_exits=5
confirmation_loss_evidence: obs=30, loss_cases=2/2, native_processes=5/5, actual_updates=1, reader_updates=0, pixel_captures=24/24, unread_response_bytes=0, truncated_response_bytes=17, readonly_reconnect_confirmed=True, old_session_rejected=True, gate_blocked=True, cpu_rgb_error=1, alpha_error=0
confirmation_loss_evidence: obs=33, loss_cases=2/2, native_processes=5/5, actual_updates=1, reader_updates=0, pixel_captures=24/24, unread_response_bytes=0, truncated_response_bytes=17, readonly_reconnect_confirmed=True, old_session_rejected=True, gate_blocked=True, cpu_rgb_error=1, alpha_error=0
scope=current_native_confirmation_unread_or_partial_pipe_disconnect_readonly_reconnect; full_response_validation_historical_committed_result_inflight_races_and_P4_completion=unverified
Ran 15 tests in 0.227s
OK
Ran 16 tests in 0.013s
OK
Ran 4 tests in 0.002s
OK
```

正常保存 save3 的双端独立复核仍通过；保存/分发/身份 15/16/4 项回归通过。

## 收口状态与下一张

CR11 从 execution_gap 调整为 ready_for_consolidated_review，当前18条分类变为10条可统一复核、7条明确执行缺口、1条策略检查。正式状态仍全部 planned；旧9/8/1审查快照和六包基线保持历史原文，新分类另存快照，不代替 F06 签收。

F01 下一张只做 CR07：一条持久已确认 A→一次较新 B 编辑→查询 A 时分开历史结果与当前观察。当前最新命令保存路径仍有该缺口，不能用本轮旧结果单独重连来替代。其余六包顺序不变，不继续增加丢响应变体。

本轮只验证本机管道未读/截断后断连；不是远程网络丢包、控制进程强制崩溃、完整产品 UI 或通用恶意响应测试。后者按已有阶段归属执行，不自动新增为 CR11 的无限条件。实验仍为17×9 RGBA8合成不透明SDR，实际输入/在途失效、预览与4K60未据此通过。

没有提交/推送/安装客户软件，没有连接或操作客户 OBS；只运行并正常关闭私有测试宿主。P4仍未通过，P7未批准产品实现。
