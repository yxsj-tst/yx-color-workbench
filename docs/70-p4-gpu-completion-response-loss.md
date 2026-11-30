# C01 / CR11：保存完成后确认响应丢失

2026-11-30。完成 CR11 的 GPU 隔离路径子集；正式 wire、角色权限与 P4 Gate 仍未签收。

## 结果

OBS 30.0.0 / 33.0.3 各完成 10 场景（5 类 × RGBA8 sRGB / RGBA16F raw），每端 40 个原生辅助进程、40 个独立控制进程。8 个确认响应丢失/截断场景，客户端首次均保持 unknown，同时保留此前已知的执行/result；后续由新控制进程只读查询同一作用域命令，不重新提交参数。

每端 20 次重连查询，参数 update 为 0、重放为 0、像素与原已执行状态逐字节一致。正常证明仍可读取时，最终 8 场景查回确认；2 个主动令完成记录不可用的场景继续 unknown，不扫描备用文件、不补写证明。错误查询摘要的首次重连不公开结果，第二次正确查询才确认。

8 个预期自退出只发生在控制辅助进程，均在完成发布及确认结果生成之后；原生执行/读回进程全部正常结束。未启动或关闭客户 OBS。

## 区分发布失败与交付失败

本轮复用现有 GPUCommandSaveService、GPUCompletionAttemptService 和唯一的完成发布器，不修改发布逻辑或 native/effect。确认服务必须先返回 save_confirmed_process_restart，之后新的控制 CLI 才在发送前退出或仅发送前半段字节。这与 CR06 的发布异常是不同边界。

新增 gpu_completion_controller.py：query 模式只调用 inspect，confirm 模式才执行受信显式确认。每个控制进程完成一次操作即结束；重连创建新的控制进程和新的原生回读，重新核对 ticket/pin、原命令身份/摘要、保存图、当前实际回读及完成记录。

新增 CompletionDeliveryGate 仅处理接收：严格检查实验 envelope 的 schema、operation、request_id、command_id、绑定和摘要，再验证 payload 状态/作用域/结果。丢失、半段、畸形、旧 request_id、矛盾字段均不能变成成功；它没有发送、执行或补写接口，may_replay 永远 false。

接收端先从确认前的有效只读响应获得已知执行/result。确认响应丢失时只将保存确认保持未知，不抹掉这些已知事实。查询 scope 不符时不向该响应调用者暴露已有结果，但内部已有事实也不被坏响应覆盖。相同命令返回冲突 result 被拒绝，不覆盖原 result。

这是私有 CLI/受信配置的实验交付 envelope，不是正式生产通信或身份授权。命令仍使用 scratch 参数到实验 gain 的映射，报告不作为正式生产 committed。

## 预定义场景

测试清单 tests/reference/gpu-completion-response-loss-profile.v0.json 在运行前固定：

| 场景 | 完成发布后的交付 | 重连预期 |
|---|---|---|
| normal | 完整正常响应 | 正常确认对照 |
| lost_response | 确认结果已生成，但 os._exit(77) 前不发送任何响应字节 | 首次 unknown，新控制进程 query 确认 |
| truncated_response | 仅 os.write 确认 envelope 的前半字节后自退出 | 半段不能确认；新进程 query 确认 |
| wrong_query_hash_then_correct | 确认响应丢失，第一次重连摘要错误，下一次正确 | 先 unknown/result=null，再确认 |
| completion_missing_after_loss | 响应丢失后将活动完成文件移至测试备用文件，保留原字节 | 两次重连都 unknown，保留已知执行/result，不认领备用文件 |

备用文件移动只在本轮明确拥有的私有场景目录内，移动前核对绝对父路径与工作区范围。原确认文件内容保留为 completion.hidden.json，查询只读固定正式路径，不搜索或重新发布备用文件。

## 每场景的进程和证据顺序

原生进程 4 个：save 实际执行一次 gain=0.5/revision=1 并保存；read1 提供确认前回读；read2/read3 分别提供两次重连的新回读。后三者均零 update，callback 仅一次初始化。

控制进程 4 个：确认前 query、唯一一次 confirm、第一次重连 query、第二次重连 query。只有 confirm 可发布；其余操作不改变原图/ticket/输入/完成记录或遗留文件。原请求只提交一次，始终保持相同 command_id、绑定与语义摘要；每次消息 request_id 独立。

控制端在丢弃/截断响应前写出 oracle 日志，仅供测试者证明“确实先成功发布”。该日志不输入接收端，不能被客户端拿来补判成功。客户端只消费实际收到的 stdout 字节。独立复核分别验证完整服务器结果、实际交付字节和客户端判定。

## 复核命令与输出原文

新仓库根目录 PowerShell，重跑实际测试换新 run 名：

```powershell
python -B tools/run_gpu_completion_response_loss_probe.py --version 30 --run delivery1
python -B tools/run_gpu_completion_response_loss_probe.py --version 33 --run delivery1
python -B tools/verify_gpu_completion_response_loss_evidence.py --run delivery1
python -B -m unittest discover -s tools -p test_gpu_completion_delivery.py
python -B -m unittest discover -s tools -p test_gpu_completion_attempt_service.py
```

输出摘要原文：

```text
gpu_completion_delivery_summary: obs=30, cases=10, native_workers=40, controller_workers=40, readonly_reconnect_queries=20, reader_updates=0, replay=0, obs64_launched=0
gpu_completion_delivery_summary: obs=33, cases=10, native_workers=40, controller_workers=40, readonly_reconnect_queries=20, reader_updates=0, replay=0, obs64_launched=0
gpu_completion_delivery_evidence: obs=30, cases=10/10, native_workers=40, controller_workers=40, lost_or_partial_confirmations=8, readonly_reconnect_queries=20, final_unknown=2, reader_updates=0, replay=0, pixel_difference=0, cpu_rgb_error=1, alpha_error=0, write_gate=blocked
gpu_completion_delivery_evidence: obs=33, cases=10/10, native_workers=40, controller_workers=40, lost_or_partial_confirmations=8, readonly_reconnect_queries=20, final_unknown=2, reader_updates=0, replay=0, pixel_difference=0, cpu_rgb_error=1, alpha_error=0, write_gate=blocked
scope=CR11_post_success_controller_delivery_loss; production_transport_auth_and_live_OBS_reconnect=unverified
..........
----------------------------------------------------------------------
Ran 10 tests in 0.005s

OK
.........
----------------------------------------------------------------------
Ran 9 tests in 0.041s

OK
```

本轮只有 Python 与文档变化，无 native/effect 变化；未重建 DLL，实际复用 EXE 9a560fcdbd28a4f84fb9d7becbc605ba05e12bafc8d8734e01b5718e4dec54c5。私有证据 review/runtime-private/gpu-completion-response-loss-{30,33}-delivery1/result.json 固定 EXE/effect/profile/源码哈希。保存全部原生记录、四个控制进程的配置/实际 stdout/stderr/退出码、测试 oracle、客户端报告、保护文件前后摘要和 raw buffer。

独立验证器不调用接收 gate 或服务 proof，重新核对请求摘要/完成证明/资源哈希/实际原生状态/CPU 像素、完整或前半 envelope、8 次自退出、每个新控制进程的 query-only 配置及零参数变更。RGBA8 RGB 最大误差 1，half/alpha 为 0，阈值没有修改。

10 项接收端检查覆盖：丢包保留已知执行、半段失败关闭、确认不授予写权、错误 scope 不泄露旧结果、旧 ID/未知 schema/重复键拒绝、冲突结果不覆盖、返回对象不污染已知事实，以及 query 控制进程不调用 confirm。

## 收口与限制

CR11 获得同一 GPU 保存关联路径的交付丢失/新控制进程查询子集证据；不是生产管道断连或真实持续 OBS 进程重连。原生加载回读正常结束后，独立控制进程检查这些受信新回读文件；持续直播、会话权限与正式传输仍由 C02/C03 整合验证。

本轮不引入新的磁盘、GPU 或并发故障。C01 复核见 [专项收口评估](71-p4-c01-exit-evidence-review.md)：停止继续增加 C01 专项故障，转 C02 最小写入口整合；正式签收仍待统一验收。未提交、推送、安装，未操作客户 OBS。
