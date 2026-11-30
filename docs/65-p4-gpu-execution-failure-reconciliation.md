# P4 GPU 执行失败与确认丢失的只读对账

2026-11-30。实验执行观察，不是持久提交协议，P4 仍未通过。

## 结果

OBS 30.0.0、33.0.3 每端各 18 场景（9 种故障/对照 × RGBA8 sRGB / RGBA16F raw），各 28 次只读查询，参数重放为 0。所有查询的原始像素与查询前逐字节一致，原生 update 次数及回调次数不增加。

每端最终分类：8 场景有命令关联的易失记录，观察到执行；4 场景有明确 update 前失败记录，确认未执行；6 场景保持未知。未知包括记录丢失、执行后辅助进程退出、update 前辅助进程退出。即使当前 gain/revision/像素刚好符合期望，也不能替代命令关联证据。

RGBA8 与 CPU 算式的 RGB 最大误差 1 个码值，half 数值和 alpha 误差 0，沿用原定阈值。新增 11 项执行观察检查及已有 16 项接纳器回归通过。全部报告保持 persistence=unverified、write_gate=blocked、may_replay=false，没有 committed、保存完成或自动重试结论。

## 衔接与记录

继续复用严格请求 codec 和 IsolatedCommandServer。前级只表明已接纳：即使原生执行失败，易失整数接纳状态仍可能是 revision 1/gain 0.5，而原生实际仍为 revision 0/gain 1。本轮不回滚这个前级状态、不据其 accepted 回执认定 GPU 已执行，也不拿它重发写入来“修复分歧”。

新增 gpu_execution_reconcile_probe.cpp，在私有原生执行侧保留一条易失记录，关联 command_id、严格解析得到的 semantic hash、执行阶段、revision、gain 和 update 次数。执行成功记录在实际 update 回调及 first/repeat GPU 读回完成后建立；update 前故障的未执行记录由明确的注入分支建立。查询只读此记录和当前状态，不调用 obs_source_update。原生队列在提交后的步骤也禁止再执行写入。

新增 gpu_execution_reconciliation.py 只消费受信实验响应。它核对请求指纹、四元实验绑定、PID、响应序号、相对基线的新 tick、记录状态、settings/revision/gain、实际 update 和 callback 次数。缺失、畸形、关联错误或分歧均降为 unknown。not_executed 也不会给出自动重试许可。

这不是旧命令结果 wire schema 的扩展。旧 scratch/no-render profile、冻结产品契约和 ready 权限都没有改变。报告是新的实验观察结构，不能作为正式提交成功回执。

## 预定义场景

tests/reference/gpu-execution-reconciliation-profile.v0.json 在执行前固定：

| 场景 | 注入/行为 | 最终执行观察 |
|---|---|---|
| healthy | 正常 update 和确认，再查询两次 | observed_applied |
| before_update_failure | 明确在 update 前停止，保留未执行记录 | not_executed |
| lost_ack_after_apply | 已应用、保留记录，不发布首次确认 | 查询后 observed_applied |
| lost_command_receipt | 已应用，确认与执行记录都缺失 | unknown |
| malformed_ack | 已应用，首次确认 JSON 畸形 | 查询后 observed_applied |
| exit_after_apply | 完成回调/读回后，辅助进程自退出 | unknown |
| exit_before_update | 未调用 update，辅助进程自退出 | unknown |
| lost_ack_before_update | 未执行记录仍在，首次确认丢失 | 查询后 not_executed |
| wrong_query_hash_then_correct | 首次查询摘要不符，随后正确查询 | 先 unknown，再 observed_applied |

退出场景以 ExitProcess(77) 注入，仅操作本轮独立辅助进程。每端实际 4 次该自退出，其他场景正常结束。没有强杀/关闭客户 OBS，也没有启动 obs64.exe。执行侧整个私有 libobs 退出，不等于模拟“关闭控制台而 OBS 继续直播”；不能据此推导控制台关闭后的产品画面行为。

每个辅助进程只有一次接纳的实验增益写入请求，之后仅发 query，attempt_apply=false、trusted_can_write=false。查询前后 buffer 必须逐字节相同；有记录的场景还核对 update/callback 计数没有增加。9 种场景分别使用独立对象图，不继承上一场景回执。

## 隐藏测试事实与客户端证据分离

故障屏障文件标记 oracle_only=true，保存本次实际 update 次数/revision/gain，用于独立验证注入确实发生。屏障只用于测试时序，字段不传入 reconcile()。原始 buffer 同样可由离线审核使用，但未知结果不能因为测试器知道注入点或看到正确画面就被改成成功。

实际客户端结论只使用首个收到的确认或同一存活执行器的只读查询。丢失记录时，查询仍能看到匹配 gain/revision，但 receipt=null，结论继续 unknown；执行器退出时没有当前查询证据，不能用隐藏的退出前文件认定某条命令完成。

单元检查另覆盖：同状态无记录、错误摘要/绑定/PID、旧序号、callback 分歧、布尔冒充计数、畸形/重复 JSON 键，以及未执行仍不可自动重试。

## 复核命令与输出原文

在新仓库根目录 PowerShell，重跑 GPU 换新 run 名：

```powershell
.\tools\build_gpu_identity_probe.ps1 -ExecutionReconcile
python -B tools/run_gpu_execution_reconcile_probe.py --version 30 --run reconcile1
python -B tools/run_gpu_execution_reconcile_probe.py --version 33 --run reconcile1
python -B tools/verify_gpu_execution_reconciliation_evidence.py --run reconcile1
python -B -m unittest discover -s tools -p test_gpu_execution_reconciliation.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

输出摘要原文：

```text
gpu_reconcile_summary: obs=30, cases=18, readonly_queries=28, unknown=6, replay=0, obs64_launched=0
gpu_reconcile_summary: obs=33, cases=18, readonly_queries=28, unknown=6, replay=0, obs64_launched=0
gpu_reconcile_evidence: obs=30, cases=18/18, readonly_queries=28, query_pixel_difference=0, replay=0, observed_applied=8, not_executed=4, unknown=6, helper_self_exits=4, cpu_rgb_error=1, alpha_error=0, write_gate=blocked
gpu_reconcile_evidence: obs=33, cases=18/18, readonly_queries=28, query_pixel_difference=0, replay=0, observed_applied=8, not_executed=4, unknown=6, helper_self_exits=4, cpu_rgb_error=1, alpha_error=0, write_gate=blocked
scope=volatile_command_receipt_live_query; durable_commit_reconnect_after_executor_exit_and_production_auth=unverified
...........
----------------------------------------------------------------------
Ran 11 tests in 0.001s

OK
................
----------------------------------------------------------------------
Ran 16 tests in 0.011s

OK
```

新增 EXE SHA256：b7f84feb5b0fbca09905640832f088089e545cc6efa2ae36624cacf57132088e。review/runtime-private/gpu-execution-reconcile-{30,33}-reconcile1/result.json 固定 EXE、effect、profile、运行库及相关 Python/C++ 源码哈希。保留接纳响应、原始首次确认、原生 receipt、只读请求和响应、客户端报告、测试 oracle、全部 first/repeat buffer 和日志/退出码。独立验证器不调用本轮 reconcile() 或 driver 的预期像素函数，按预定义注入核对原始证据、未知分支、查询像素和 CPU 参考。

## 边界与下一步

记录仅在原生执行器内存中，本轮没有持久记录、原子事务、断电或跨进程命令对账。未覆盖 update 已调用而 callback 尚未完成时的退出、GPU/device/API 实际失败、并发修改、超时后迟到写入、磁盘错误，或新执行器中的旧命令识别。

响应来自受信实验邮箱，没有新增生产对端认证、写权限、签名或完整性保护。PID/序号关联只能用于此固定执行器实验；不替代生产会话身份。四元身份沿用上一轮实验代理，非完整产品场景集合身份。

write_gate=blocked 是实验观察结论，驱动遵守只读且原生后续步骤拒绝写入；尚未把这一结论接到正式产品全局写入口。前级接纳状态分歧没有自动修复，需要将来明确的对账与人工决策契约。没有真实相机、HLG/Log、正式调色、预览、节目输出或 4K60 验收。

P4 与正式 18 项验收状态不变。未提交、推送、安装，未启动或关闭客户 OBS。下一步建议设计并验证执行记录与已有保存完成确认的关联：进程重启后有何证据才能确认该命令，而非只确认参数恰好相同；证据不足继续 unknown，不自动重放。
