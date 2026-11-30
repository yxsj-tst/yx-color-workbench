# P4 Windows 对端身份与只读管道权限门禁

日期：2026-11-30。新增显式管道 DACL、双方内核对端进程检查及只读接入验证。P4 整体未通过；Windows 身份检查不等于产品角色授权。

## 身份来源与时序

`windows_pipe_identity.py` 使用 Win32 API 创建/连接管道，在共享密钥握手与应用 hello 之前检查实际对端。服务端用 GetNamedPipeClientProcessId，客户端用 GetNamedPipeServerProcessId；PID 不从对端 JSON 获取。随后打开原进程句柄，读取创建时间、映像路径、进程主令牌的用户 SID、登录 SID、AuthenticationId、终端会话和完整性级别，并与可信启动器预先锁定的完整身份比较。

创建时间用于拒绝仅 PID 相同但不是预期进程的候选；持有原进程句柄并在请求边界检查其存活，不把 PID 当作持久身份。此处检查进程主令牌，不声称完成线程模拟身份验证、持续令牌变更检测、代码签名或进程内代码完整性证明。

已知对端由测试启动器在给子进程输入前取得身份并固定，身份策略只通过可信父进程 stdin 传入，不来自通信请求。通过身份检查后仍要通过原有临时共享密钥认证、严格 hello/bind/observe 和完整目标绑定。任何身份失败都不降级到未验证模式。

官方接口依据：[GetNamedPipeClientProcessId](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeclientprocessid)、[GetNamedPipeServerProcessId](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getnamedpipeserverprocessid)、[Access Tokens](https://learn.microsoft.com/en-us/windows/win32/secauthz/access-tokens)、[TOKEN_STATISTICS](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-token_statistics)。仅依赖公开 API，包装代码为本项目实验实现。

## 管道访问范围

新模式使用受保护 DACL，只给当前登录 SID 一条允许 ACE；实际创建后，服务端读取安全描述符逐项复核，客户端连接后也重新核对。拒绝默认、继承、空、Everyone/匿名或权限更宽的描述符；没有把管道名随机性当成访问控制。

客户端请求单独的数据/属性/READ_CONTROL/SYNCHRONIZE 权限，掩码 0x120183，不使用 GENERIC_WRITE，不包含 FILE_CREATE_PIPE_INSTANCE 的 0x4 位。服务端只创建一个实例并复用，首次创建使用 FIRST_PIPE_INSTANCE，已有同名对象直接失败，不连接认领。微软说明 FILE_GENERIC_WRITE 会包含与创建管道实例相同的权限位，因此应使用单项权限。[Named Pipe Security and Access Rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights)。

创建时同时设置 PIPE_REJECT_REMOTE_CLIENTS；这是代码实际提交给 Win32 的配置，本轮没有跨主机 SMB 实测，也没有修改防火墙、账号或本机安全策略。[CreateNamedPipeW](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-createnamedpipew)。客户端只允许本机实验命名空间，并使用 identification 级 SQOS，不请求可用于服务端委托的身份范围。

新模式由可信运行器显式启用。旧未验证测试适配器保留为对照，不能作为产品安全入口：新客户端会拒绝旧默认 DACL，新服务端的最小权限也不向旧客户端自动扩大权限。没有失败后自动改用旧连接的逻辑。

## 权限与角色

Windows 用户/登录会话只用于限定本次本机连接。没有将“同用户”“同登录 SID”“映像路径相同”或持有密钥转换为调试师身份。所有模式仍只接受 hello/bind/observe，role=technician 等字段被严格消息白名单拒绝；没有写许可或角色授予。

独立启动的正式产品如何发现并信任对端、如何授予内部调试师与客户受限权限，尚未实现。本轮可信启动器不是生产授权服务。签名校验、同用户恶意程序/注入、管理员攻击、跨账号/跨登录会话/UAC 实际组合、完整握手超时与洪泛处理仍未验证。

## 实测

4 组 Win32 单元检查通过：当前进程身份稳定；真实管道只有预期受保护 ACE；已有名字拒绝；过宽/继承/错误登录描述符拒绝。

13 个独立进程管道场景通过：正常连接，错误客户端 PID/创建时间，错误服务端 PID/创建时间，客户端预期 SID/AuthenticationId/完整性级别不符，错误密钥，自称角色，旧默认服务端 DACL，正常重连，认证失败后正常重连。

PID/创建时间不符通过两个真实进程的 Windows API 读取验证。SID/登录/完整性不符场景改变的是可信测试策略的预期字段，实际辅助进程仍在同一 Windows 用户/登录会话运行；不能把这些结果称为已运行跨账号、远程或不同 UAC 进程。所有拒绝场景的观察提供者读取次数为 0，未输出观察数据。认证失败后再次连接可正常建立只读会话。

OBS 30.0.0、33.0.3 各运行 2 个已验证对端场景：正常连续观察、写请求拒绝。总计 4 场景、6 次原生 UI 线程读取，控制写入为 0。双向身份均从 Windows 内核读取并匹配预期，实际 DACL 受保护，门禁通过后 write_gate 仍为 blocked。

会话 15 组、原生读取游标 3 组回归通过，旧录制实验 8 场景/9 连接回归通过。旧实验的错误密钥分支在异常处理类初始化前抛错，回归发现后已修正初始化顺序；失败 peerRegression1 保留，完整回归使用 peerRegression2，没有放宽判据。

peerFirst1 是单场景冒烟，peer1 为首轮 12 场景，最终 peer2 加入认证失败后重连，共 13 场景；旧证据保留。

## 命令与输出

在新仓库根目录运行。peer2、peerLive1、peerRegression2 是已存在的本轮证据名，重跑请换名。

```powershell
python -B tools/test_windows_pipe_identity.py
python -B tools/run_windows_peer_probe.py --run peer2
python -B tools/verify_windows_peer_evidence.py --run peer2
python -B tools/run_live_control_pipe_probe.py --version 30 --run peerLive1 --verified-peers --case gate_smoke
python -B tools/run_live_control_pipe_probe.py --version 33 --run peerLive1 --verified-peers --case gate_smoke
python -B tools/verify_live_control_evidence.py --run peerLive1 --gate-smoke
python -B tools/test_control_session_lab.py
python -B tools/test_live_obs_observation.py
python -B tools/run_control_pipe_probe.py --run peerRegression2
python -B tools/verify_control_pipe_evidence.py --run peerRegression2
```

输出原文（省略逐项名称）：

```text
Ran 4 tests in 0.002s

OK
windows_peer_summary: cases=13, kernel_identity_verified=True, explicit_logon_dacl=True, role_grants=0, writes=0, obs_launches=0
windows_peer_evidence: cases=13, kernel_pid_creation_token_checked=True, explicit_logon_acl_checked=True, peer_mismatch_reads=0, roles_granted=0
scope=trusted_launcher_pinned_local_peers; real_cross_account_remote_UAC_injection_and_product_role_authorization=unverified
live_control_summary: obs=30, cases=2, native_queries=3, control_writes=0, recorded_fallback=0
live_control_summary: obs=33, cases=2, native_queries=3, control_writes=0, recorded_fallback=0
live_control_peer_gate: obs=30, cases=2, native_queries=3, kernel_peer_verified=True, control_writes=0
live_control_peer_gate: obs=33, cases=2, native_queries=3, kernel_peer_verified=True, control_writes=0
Ran 15 tests in 0.011s

OK
Ran 3 tests in 0.005s

OK
control_pipe_summary: cases=8, connections=9, wrong_key_denied=True, write_requests_denied=True, reconnect_session_reused=False, obs_launches=0
```

本轮只改 Python/文档，没有改 C 或重建/部署 DLL；实际读取使用前轮已部署的 DCF634E588EC57A8490731A7BF505CE7751F2EF93146208F0D11D2F6CE55634A 探针。私有证据位于 `review/runtime-private/windows-peer-peer2/`、`live-control-{30,33}-peerLive1-{case}/` 和 `control-pipe-peerRegression2/`。包含实际 ACL、两端内核身份、协议输出及摘要，没有保存认证密钥。

最终进程查询 peer2-final-processes.json 记录 OBS 数量为 0。git diff --check 无输出；当前文件未跟踪，该命令不覆盖未跟踪文件，实际 Win32/Python 运行证据如上。

## 下一步与 P4 状态

只读通信现在有双端实际状态读取和局部 Windows 门禁证据，但正式角色授权、端点发现、原生生产帧协议和写许可仍未完成。18 项正式验收不因此签收。

下一步转向隔离 GPU 恒等渲染与像素校验，先证明渲染链路不意外改画面，再谈调色算法和预览帧。权限剩余项明确保留，不把只读门禁实验当作生产交付。未提交，未操作客户 OBS。

## 2026-11-30 更新：GPU 纹理层基线

已开始 GPU 主链路并完成离屏纹理层恒等验证，见[像素基线](59-p4-gpu-identity-texture-baseline.md)。不是源/滤镜合成或预览，也没有据此关闭本页生产权限缺口。
