# C02-S3a 本机可信会话接入原生 GPU 入口

2026-11-30。状态：可信启动方预登记的本机对端→原生会话→既有 GPU 写入口隔离子集通过；不是生产技师账号/授权系统已完成。C02/P4 未整体通过。

## 原生接入

新增 c02_native_session_gpu_probe.cpp 与 c02_native_pipe_session.inc。以前 S2c 的 timer 脚本直接准备许可和调用 submit；本轮 timer 只服务原生管道 I/O。写调用来自管道中的已登记连接，沿用同一个 submit 内的真实前端上下文、安装/滤镜身份、revision、首次 settings 更新与 GPU render 路径；没有由 Python 改 settings、投递模拟 can_write 票据或另建写执行器。

服务端使用 CreateNamedPipe，显式 protected DACL 只赋当前 logon SID 的 0x120183 权限，配置 FIRST_PIPE_INSTANCE 和 REJECT_REMOTE_CLIENTS。连接通过 GetNamedPipeClientProcessId 获得真实 PID；OpenProcess 后核对创建时间、用户 SID、logon SID、AuthenticationId、terminal session、integrity RID 与 image path，逐项匹配可信启动方的登记。核对结果来自 Win32 查询，不来自客户端帧。保留进程句柄并在写入前检查存活，降低仅复用 PID 造成的误认。

客户端也用内核 GetNamedPipeServerProcessId 与进程创建时间/令牌/路径，核对本轮自行启动的私有 OBS，并核验实际管道 ACL；没有根据管道名字就信任服务器。

每个通过身份核对的连接生成新的 connection_session_id；server_incarnation 在本次原生宿主启动时生成。原生 PeerSession 只在 UI owner 内登记，实际句柄和一次性许可不由 wire 构造。断开立即关闭进程句柄、清空当前登记和许可；帧内旧 session ID 不匹配当前登记时拒绝；观察操作不创建许可。

## 本轮授权来源与边界

默认没有许可。可信测试启动方在宿主启动前预置 policy.json：固定登记该启动方进程的完整身份，且只给**第二个通过内核核对的连接**一次受限许可。原生端仅加载一次策略，发放即标记该授权已消费，第三个连接没有许可。外来进程不计入已核实连接序号。

这个 connection ordinal 是明确的实验授权夹具，作用是替代 timer 内的直接 grant，并提供真实正例；不是产品的技师授权交互。第一次连接默认拒写；第二次虽是重连，但得到的是预先登记的另一条新授权，不能概括成“所有重连都拒写”。第三次没有新授权，证明不会继承第二次的旧许可。生产中应由受信 host policy/角色决策登记具体连接，不应照搬序号规则。

同一 logon SID 只是管道访问范围，不能自动获权：测试启动一个同用户、同 logon SID 的另一个 Python 进程，其 PID 与创建时间不同，原生端实际拒绝会话，没有进入写入口。

安装锚点、binding 和授权 policy 仍由可信夹具预置；本轮未证明其 ACL/抗篡改、恶意同用户进程注入/句柄转移、线程模拟令牌、跨账号/UAC/远程会话、PID 重用实测或签名程序认证。进程身份 pinning 不等于完整应用角色授权。

## 实验帧不是正式命令协议

本轮单独使用固定 77 字节、little-endian 的封闭帧：magic 8、operation uint32、reserved flags uint32、connection_session_id 37（36 字符+NUL）、generation uint64、revision/value int64。只接受 submit/observe；保留位非零、magic 错误、未知 operation、generation 超过 uint32 或帧长不符均拒绝。请求没有 role、can_write、许可路径或任意文件名字段。

reserved flags=1 用于验证客户端自报授权位不能解锁；它不是对旧 JSON role 字段已经完成原生严格解析的证明。既有只读会话协议和冻结产品契约不修改。observe 返回本次观察与门禁状态，不是 C01 的 command receipt 历史查询。

管道 accept/read/write 使用 overlapped I/O，UI owner 轮询和有界完成等待；只在本轮私有宿主执行。客户端读取有超时，不无限等待。服务端对身份不符连接发送拒绝后，保留短暂读取窗口再断开，期间不会登记会话或处理命令。退出前取消并等待挂起 accept 完成，避免 OVERLAPPED 生命周期越过卸载。

## 最终用例与实际 GPU 证据

[8 帧执行卡](../review/c02-native-session-acceptance-v0-lab.csv)及[9 点像素卡](../review/c02-native-session-gpu-pixels-v0-lab.json)固定本轮预期。每端另核对 3 个真实会话和 1 个外来进程。

| 路径 | 结果 / 总 update 次数 |
|---|---|
| 第一个核实连接，默认无许可 | blocked / 0 |
| 客户端设置 reserved 授权位 | invalid_frame / 0 |
| 错误 magic | invalid_frame / 0 |
| 同用户外来进程连接 | peer_mismatch；不登记、不发许可 / 0 |
| 第二个核实连接，匹配预登记一次授权 | applied，真实 gain=0.5、revision=1 / 1 |
| 在同一连接继续写 | blocked，许可已消费 / 1 |
| 第三个连接发送第二个连接的 ID | stale_session / 1 |
| 第三个连接使用自己的新 ID 写入 | blocked，没有新授权 / 1 |
| 第三个连接 observe | 当前观察，不赋予许可 / 1 |

原生侧 baseline+8 帧读回共 9 次断言；离线核验每点 first/repeat 完全相同，7 组相邻不变性成立（6 次拒写+1 次 observe）。获准请求的像素与 baseline 明确不同；每点独立 CPU sRGB gain 参考最大 RGB 误差 1 码值、alpha 误差 0，没有放宽像素阈值。

独立验证器还检查 native identity 日志逐项等于预登记值、外来进程确为相同用户但不同 PID、3 个不同 session UUID、同一 server incarnation、许可 false/true/false、原始 77 字节帧、实际加载 DLL/源码/effect/运行库/证据哈希、当前帧输入 render 与 callback revision、最终保存参数、已有集合 SHA256 未变和滤镜全部销毁。两端均正常退出。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_native_session_gpu_probe.ps1
python -B tools/run_c02_native_session_gpu_probe.py --version 30 --run ses3
python -B tools/run_c02_native_session_gpu_probe.py --version 33 --run ses3
python -B tools/verify_c02_native_session_gpu_evidence.py --run ses3
python -B tools/verify_c02_frontend_gpu_evidence.py --run gpu3
python -B tools/test_windows_pipe_identity.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

ses3 已保留，新运行必须改用未使用标签；仅复核时直接运行 verify。构建覆盖本 S3a DLL 后需重新运行产生对应源码/EXE 哈希的证据。旧 S2c 组件未改，可继续独立复核。

原始输出：

```text
c02_native_session: obs=30, frames=8, actual_updates=1, verified_sessions=3, foreign_process_rejected=1, reconnect_blocked=True, pixel_captures=9, normal_exit=True
c02_native_session: obs=33, frames=8, actual_updates=1, verified_sessions=3, foreign_process_rejected=1, reconnect_blocked=True, pixel_captures=9, normal_exit=True
native_session_evidence: obs=30, frames=8/8, kernel_verified_sessions=3, same_user_foreign_process_rejected=1, actual_updates=1, pixels=9/9, unchanged_pairs=7/7, reconnect_blocked=True, cpu_rgb_error=1, alpha_error=0
native_session_evidence: obs=33, frames=8/8, kernel_verified_sessions=3, same_user_foreign_process_rejected=1, actual_updates=1, pixels=9/9, unchanged_pairs=7/7, reconnect_blocked=True, cpu_rgb_error=1, alpha_error=0
scope=trusted_launcher_pinned_native_local_session_to_GPU; product_roles_formal_JSON_receipts_real_input_inflight_races_and_P4_completion=unverified
Ran 4 tests in 0.002s
OK
Ran 16 tests in 0.011s
OK
```

最终 DLL SHA256：2efddf3cfbece7b8b1c2bb17d4589b6460c65b303b09097a0149a53570b81ecd。最终 evidence：review/runtime-private/c02-native-session-gpu-{30,33}-ses3/result.json。S2c gpu3 两端像素证据仍通过。

ses1 已执行完原生路径，但运行器因遗漏像素卡文件而未写完成 manifest，不作为最终证据；ses2 暴露拒绝响应发出后立即 DisconnectNamedPipe 可能使轮询客户端读不到原因，属于响应投递竞态，原生端始终拒绝了该进程。修正后 ses3 两端通过。早期目录保留，不补写成成功。

## 下一张与未关闭项

下一张仅 S3b：把现有严格命令请求与回执/幂等查询接到这个 native session→submit 路径，保留原生唯一变更入口；不能将 Python 接纳器状态作为已执行证据，也不能只凭参数相同补命令回执。

正式 JSON 写协议、command_id/语义摘要/重复命令去重、持久服务绑定、完整技师授权、C01 保存完成记录仍未整合。S4 的 CR12 真正在途失效与 CR16 临时观察失败、真实输入解释变化、同入口完整身份故障矩阵、预览/性能仍待。当前只有 17×9 RGBA8 不透明合成 SDR，不证明 HDR/Log/4K60 或真实客户设备安全交付。

本轮只启动并正常关闭私有 portable OBS、部署私有 DLL；没有连接或操作客户 OBS，没有提交/推送或安装客户软件。C02 保持 partial_evidence，18 项正式命令验收保持 planned。


## 2026-11-30 更新：C02-S3b

严格请求、原生进程内回执与幂等查询已接同一会话/GPU路径，两端各 31 请求、32 点像素通过，见 [本轮结果](78-c02-native-strict-command-and-volatile-receipts.md)。回执保存状态仍 unconfirmed，不代表跨重启持久完成。下一张仅关联现有 C01 保存完成证据与正常重启正例；C02/P4 未通过、正式验收仍 planned。最新快照 review/p4-closeout-worklist-c02-s3b-2026-11-30.csv。
