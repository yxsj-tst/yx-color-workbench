# P4 只读控制会话接入运行中的隔离 OBS

日期：2026-11-30。已打通客户端管道 → 只读代理 → 测试查询邮箱 → OBS UI 线程实际 settings 读取。P4 整体未通过，不是正式生产通信或预览帧传输。

## 实现

`prototype_live_observer.inc` 在隔离 OBS 内保持 UI 线程定时回调，消费启动前已严格解析、固定摘要的 query 槽位。原生包装层检查所有槽位均为 query，并强制关闭写分发；客户端无法传入任意 OBS 命令或文件路径。默认每次测试 16 个槽位，实验空闲超时约 30 秒后正常关闭本次私有宿主。

`live_obs_observation.py` 每次读取发出一个新的槽位触发，等待对应严格响应；OBS 原生回调每次重新检查真实安装/上下文/源/滤镜并读取参数，生成新的 observation_id。代理不把已存在的结果行当作新观察。

代理打开原 OBS 进程的同步句柄并保存原生 ready 实例标识；原进程结束、实例变化、读超时或没有合法观察时返回不可用。这里的进程句柄只用于本次后台读取的生命周期，不是生产对端认证，也不从客户端请求取 PID。

代理重启时，旧响应只用于建立已消费游标，再触发新槽位。若旧代理留下在途请求、部分结果或不匹配游标，则拒绝初始化，不把迟到结果归给新请求。正常完成读取后的代理重启已有实际验证；在途游标拒绝是辅助函数测试，尚未证明在途崩溃的自动恢复可用性。

控制响应新增明确来源 live_obs_settings_observation；录制来源仍是 recorded_test_observation，客户端必须显式期望对应来源，不能静默互换。消息仍是实验 schema/version，不冻结产品 wire 协议。新草案见 [live-read.v0-lab](../review/control-session-live-read.v0-lab.json)，上轮录制草案保留。

此处读取的是正在运行的 SDK passthrough 测试滤镜整数参数/身份，不是相机实时视频、实际 Sony/Magewell 输入或 GPU 预览像素。输入解释仍是实验 scratch 声明。

## 双端实际场景

OBS 30.0.0、33.0.3 各 7 场景、15 次原生 query，共 14 场景、30 次 UI 线程读取。每个场景从启动到结束保持同一 OBS 进程；代理重启场景也不重启 OBS。

| 场景 | 每端原生查询 | 实际结果 |
|---|---:|---|
| 连续绑定/观察 | 3 | 三次新观察 ID，管道观察与原生回复相符 |
| 写请求拒绝 | 0 | 未触达原生读取器，更未执行写命令 |
| 客户端自行退出后重连 | 3 | OBS 继续运行；新会话重新绑定，生成新观察 |
| 代理退出后重新启动 | 4 | OBS 继续运行；新代理实例/会话，不重用前两次回复 |
| 会话中输入解释标记变化 | 2 | 后续无合法观察，清除绑定，不返回缓存 |
| 会话中滤镜实例 ID 变化 | 2 | 旧身份失效，清除绑定，不返回缓存 |
| OBS 正常退出 | 1 | 后续观察不可用，清除绑定，不降级为录制来源 |

输入与滤镜变化由可信测试回调在 OBS UI 线程明确注入：分别修改实验 input 字段和滤镜实例 ID，不是 GUI 删除重建、物理相机信号变化或第三方插件竞态。它们是测试驱动的外部改动，不能计作协议写入。除此之外完整 sources 比较保持一致，a/b/revision 未被协议改动；所有管道写请求继续被拒绝，write_gate 始终 blocked。

OBS 退出场景通过可信测试 stop 文件让本次宿主正常关闭，不是控制协议新增的关闭操作。客户端自行退出只结束辅助客户端；代理关闭进程句柄不会关闭 OBS。运行器最后仅关闭本次启动的隔离宿主，不操作客户 OBS。

## 修正与回归

自查补了代理重新启动时的结果游标检查：不得从已有结果文件第 1 行重新开始返回“实时”数据。live1 为首轮，live2 加入代理重启，最终 live3 加入未解决在途游标的拒绝边界；旧证据均保留。

会话测试当前 15 组，新增来源必须显式匹配；游标测试 3 组，覆盖完整游标、在途/部分/不匹配结果、错误关联和超出槽位。测试方法拆分时一度出现局部变量作用域错误，已修正测试代码后重跑，没有修改判据。

录制后端的 8 场景/9 连接回归通过。旧保存确认 success 在同一新 DLL 下两端各 31 检查通过、查询零更新；响应编解码 9 组回归通过。

## 构建、命令与证据

本轮新增 C 原生回调，已构建并部署到两个私有 portable 宿主，实际加载同一 DLL：

`dcf634e588ec57a8490731a7bf505ce7751f2ef93146208f0d11d2f6ce55634a`

在新仓库根目录复验；live3/liveRegression1 是已存在证据名，重跑实际运行器请换名。运行器使用前轮 recoveryBase1 的成功私有基线创建新的唯一上下文和滤镜身份，不覆盖旧测试场景。

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/test_control_session_lab.py
python -B tools/test_live_obs_observation.py
python -B tools/run_live_control_pipe_probe.py --version 30 --run live3
python -B tools/run_live_control_pipe_probe.py --version 33 --run live3
python -B tools/verify_live_control_evidence.py --run live3
python -B tools/run_control_pipe_probe.py --run liveRegression1
python -B tools/verify_control_pipe_evidence.py --run liveRegression1
python -B tools/run_persistence_confirm_probe.py --version 30 --run liveRegression1 --case success --full-identity --emit-results
python -B tools/run_persistence_confirm_probe.py --version 33 --run liveRegression1 --case success --full-identity --emit-results
python -B tools/test_command_result_codec.py
```

自测输出原文（省略逐项测试与场景名）：

```text
Ran 15 tests in 0.010s

OK
Ran 3 tests in 0.007s

OK
control_pipe_summary: cases=8, connections=9, wrong_key_denied=True, write_requests_denied=True, reconnect_session_reused=False, obs_launches=0
persistence_case: obs=30, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=30, cases=1, checks=31, query_updates=0
persistence_case: obs=33, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=33, cases=1, checks=31, query_updates=0
Ran 9 tests in 0.007s

OK
negative_response_variants=27
live_control_summary: obs=30, cases=7, native_queries=15, control_writes=0, recorded_fallback=0
live_control_summary: obs=33, cases=7, native_queries=15, control_writes=0, recorded_fallback=0
live_control_evidence: obs=30, cases=7, native_queries=15, control_writes=0, broker_restart_fresh=True, input_filter_exit_invalidates=True
live_control_evidence: obs=33, cases=7, native_queries=15, control_writes=0, broker_restart_fresh=True, input_filter_exit_invalidates=True
same_dll_sha256=dcf634e588ec57a8490731a7bf505ce7751f2ef93146208f0d11d2f6ce55634a
scope=live_scratch_filter_settings_readonly; preview_pixels_production_peer_identity_permissions_and_arbitrary_device_inputs=unverified
```

最终证据为 `review/runtime-private/live-control-{30,33}-live3-{case}/`：原生查询槽位/响应、实际进程 ready、前后场景、管道端输出、代理重启输出和摘要。离线校验逐条关联管道观察 ID 与原生结果，核对只读请求、源字段和预期故障。

最终进程查询 live3-final-processes.json 中 OBS 数量为 0。git diff --check 无输出；当前文件未跟踪，该命令不覆盖未跟踪文件，原生构建及 Python 运行证据如上。

## 当前边界与下一步

这是客户端管道加可信测试邮箱的完整实验路径，尚非客户端直连 OBS 的生产原生端点。单代理、单次在途读取、固定槽位、超时和轮询均是实验限制；没有实时性能或帧率承诺。实际读取仍使用临时测试密钥，未完成 Windows 对端 SID/令牌、DACL、拒绝远程连接及产品角色授权。

CR12 现有正在运行的 OBS 实验 input/滤镜 ID 变化证据，但物理输入变化、真正源切换与其他控制端并发尚未关闭；CR16 有 OBS 退出导致观察不可用的证据，但暂时阻塞后恢复尚未验证。正式 18 项验收不据此签收，P4 继续未通过。

下一步落实通信入口的操作系统对端身份与权限门禁，仍保持只读；同一 Windows 用户不能直接等同于“调试师”角色。通过后再推进 GPU 恒等/调色及预览原型。未提交，未操作客户 OBS。

## 2026-11-30 更新：显式 Windows 门禁模式

已加入可信启动器固定对端身份、显式 DACL 的只读模式，见[Windows 门禁](58-p4-windows-peer-identity-gate.md)。新模式已连双端实际读取；上文旧模式保留历史实验范围，不能当作安全入口回退。尚无产品角色授予或跨账号/远程实际测试。
