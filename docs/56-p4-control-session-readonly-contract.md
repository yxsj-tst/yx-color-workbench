# P4 控制通信最小契约与只读管道实验

日期：2026-11-30。开始通信主链路：形成只读会话候选契约，并运行两个独立进程的 Windows 管道实验。不是正式产品协议冻结或生产鉴权完成；四份已冻结领域契约保持不变，P4 整体未通过。

## 最小切片

首个切片只支持 hello、bind、observe。所有状态和响应的 write_gate 固定为 blocked，不连接任何写分发器，不接受 submit、角色、文件路径或请求自带许可。

```text
new → hello 协商 → negotiated → bind 完整身份 → readonly_bound → observe
任意断线/协议错误 → closed
目标/输入变化或观察缺失 → 清除绑定 → negotiated
重连 → 新 session，不继承绑定或权限
```

hello 协商实验协议版本 1，不代表色彩参数、输入 profile 或资源兼容性已确认。bind 必须核对安装/上下文/源/滤镜四元组；名称和 PID 不代替完整身份。服务端实例 ID 随进程启动生成，会话 ID 随连接生成，绑定 epoch 随成功绑定生成；它们只防旧连接上下文混用，不是授权凭证。

observe 要求当前 session、server_instance 和 binding_epoch 全部吻合，每次重新向观察提供者读取；目标或输入解释变化则撤销绑定，不返回旧观察。观察暂不可用返回 null payload，不用零值或缓存冒充。请求 ID 不重复，实验会话最多 128 次请求，超出关闭，不通过淘汰旧 ID 继续接受重放。

JSON 使用 UTF-8、精确字段白名单、重复键/非有限数拒绝和 64 KiB 消息上限；未知版本、schema、操作、字段、过大或非法消息均关闭会话。客户端核对响应的请求/会话/实例/epoch、目标和输入摘要，拒绝 ready、未知能力或把录制数据宣称为 live。上限是实验配置，不是产品性能承诺。

机器草案：[control-session-v0-lab.json](../review/control-session-v0-lab.json)。实验代码在 tools/，不写入冻结 contracts/。

## 权限边界：当前与后续

当前只有可信测试父进程分配的临时共享密钥，通过子进程 stdin 传递；不进命令行、文件或日志。实际使用 Python 3.12.10 multiprocessing.connection 的 AF_PIPE、send_bytes/recv_bytes，不使用会自动反序列化 pickle 的 recv。标准库提供的共享密钥挑战认证只证明对方知道该测试密钥，不证明 Windows 身份、进程映像或产品角色。[Python 3.12 multiprocessing 文档](https://docs.python.org/3.12/library/multiprocessing.html#listeners-and-clients)。

Windows 命名管道只是本机候选，不沿用旧项目管道名、PROTO_VERSION 或代码。当前适配器使用标准库消息边界，不把其封装/认证字节格式冻结为未来 C/其他语言的生产 wire 协议。

生产写入口必须分别满足以下条件，目前尚未实现：

1. 服务端根据操作系统验证对端身份及允许范围，不能信任客户端自称 technician/customer。
2. 连接协商和完整资源绑定成功后仍默认只读。
3. 服务端明确授予的写许可须绑定当前会话、服务端实例、目标、输入解释与操作范围；不得由磁盘登记、UI 缓存或 committed 状态推导。
4. 每条写命令仍需兼容性及 expected_revision 检查；客户仅限已交付备份/恢复范围，不能取得调色或输入解释权限。
5. 断线、服务端重启、绑定/输入变化、许可失效时撤销写许可，OBS 最后有效实时状态不自动回滚。

默认管道安全描述符不能当作产品认证；微软说明默认 DACL 还可能给 Everyone/匿名读取权限。生产候选需显式核对 DACL、对端令牌/SID、完整性级别及拒绝远程连接等，不以随机名字代替访问控制。[Named Pipe Security and Access Rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights)、[CreateNamedPipeW](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-createnamedpipew)。这些安全项本轮未验证，也没有宣称管道内消息已加密。

## 实现与证据

- control_session_lab.py：双向严格消息校验、只读会话模型和录制观察提供者。
- control_pipe_worker.py：独立服务端/客户端进程，临时密钥认证后传 bytes/JSON。
- run_control_pipe_probe.py：8 场景运行器和证据保留。
- test_control_session_lab.py：14 组状态、字段、客户端关联及拒绝边界测试。

实际管道场景：正常协商/绑定/观察、拒绝写请求、未知 schema、超长消息、未绑定观察、错误密钥、客户端自行退出、两次连接重连。共 8 场景、9 次连接；错误密钥时观察提供者读取次数为 0，写请求也没有触达提供者。客户端自行退出只结束本次辅助进程，服务端清除绑定，测试数据文件摘要不变。

**后端是录制的测试观察，不是当前 OBS 画面。** 每条成功响应均标记 recorded_test_observation，保留原 observation_id，不伪造新的实时时点。本轮没有启动 OBS，也没有验证 OBS 30/33 的新通信接入。目标/输入在途变化和观察缺失目前是会话模型测试，不代替真实运行时竞态验证。

pipe1 是首轮；完善客户端响应/绑定关联校验后保留 pipe2、pipe3，最终证据为 pipe3，旧目录未覆盖。私有路径为 `review/runtime-private/control-pipe-pipe3/`，含客户端/服务端输出、进程状态及摘要；没有保存认证密钥。

## 可粘贴验收命令与输出

在新仓库根目录执行，实际测试的 pipe3 已存在，重跑请换名。需要已有 completion-boundary-30-completion1 的录制观察。

```powershell
python -B tools/test_control_session_lab.py
python -B tools/run_control_pipe_probe.py --run pipe3
python -B tools/verify_control_pipe_evidence.py --run pipe3
```

输出原文（省略逐项测试名和场景明细）：

```text
Ran 14 tests in 0.010s

OK
control_pipe_summary: cases=8, connections=9, wrong_key_denied=True, write_requests_denied=True, reconnect_session_reused=False, obs_launches=0
control_pipe_evidence: cases=8, connections=9, writes_denied=True, wrong_key_denied=True, reconnect_reuses_session=False
backend=recorded_test_observation; live_obs_peer_identity_dacl_remote_rejection_and_production_framing=not_verified
```

本轮只新增 Python、实验草案和文档，没有改 C、重建/部署 DLL、操作客户 OBS 或提交。未触碰旧项目仓库和已冻结领域契约。

git diff --check 无输出；当前文件未跟踪，该命令不覆盖未跟踪文件，实际 Python 运行证据如上。

## 下一步

把只读观察提供者接入隔离 OBS 的真实读取接口，先验证协商/绑定/查询到实际状态的完整路径。继续禁止任何写命令，不把录制观察或测试密钥用作正式接入；之后补操作系统对端身份与权限，再讨论写许可。GPU 调色与预览仍待后续独立验证。

## 2026-11-30 更新：真实观察后端

已加入显式 live_obs_settings_observation 来源并接入运行中隔离 OBS，见[真实只读接口](57-p4-live-obs-readonly-control.md)。上文录制实验及 machine 草案保持历史范围；客户端必须显式选择来源，不能将旧录制数据当作 live。当前会话测试为 15 组，仍不开放写命令或生产权限。
