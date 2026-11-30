# C01 专项收口评估与 C02 整合前置

2026-11-30。结论：C01 的本机 GPU 实验链已具备进入 C02 整合的证据，停止继续增加本专项支线。状态记为 prototype_ready_for_integration，不是 C01 正式签收、18 项正式通过或 P4 Gate 通过。

## 退出条件复核

| C01 条件 | 本轮复核 |
|---|---|
| 命令与具体 GPU 状态关联 | docs/67：原命令/摘要/result revision 随实际 settings 保存，状态摘要、输入上下文和像素明确关联 |
| 保存与新进程回读 | docs/67/70：明确 process_restart_readback，参数相同但命令/完成证据缺失仍未知 |
| 历史结果与新编辑分开 | docs/68：旧 result=revision 1，当前 observed=revision 2，同值新 revision 也分开 |
| 完成发布失败不抹掉执行事实 | docs/69：未知保留 known result，不重试/回滚；已发布后的错误允许只读核实 |
| 正常确认丢失后只读查回 | docs/70：新的控制进程查询同一作用域命令，不再次 submit/confirm；缺证据继续未知 |
| 查询零参数更新、零重放 | 上述数据集均有 update/callback、文件摘要、原始像素和独立核验 |
| 保存不等于解除门禁或批准 | CR10/CR17 为实验返回/策略守卫子集，所有返回 blocked/may_replay=false；正式全局守卫转 C02，批准界面转 P5 |

8 项归属及残余边界见 [C01 证据复核表](../review/p4-c01-exit-evidence-review-2026-11-30.csv)。CR10/CR17 的评估明确是策略/门禁子集，不伪称已实现完整产品角色或交付状态。

这次收拢的是 docs/66 定义的技术原型证据范围。既有实验使用受信本机启动器、文件/CLI、实验上下文与实例代理，不能因为多个实验通过就宣称完整真实写入口已验收；这些缺口保留并明确归属 C02/C05。C01 不再因“完整安装器/全套调色功能/生产账号体系尚未实现”无限增加任务。

## 当前数据复核

本轮重新运行 docs/67、68、69 的独立离线验证器，均通过，并完成 docs/70 新数据的独立复核。没有重跑旧全部原生矩阵，没有据此宣称新增实时性能或设备支持。

可粘贴复核命令：

```powershell
python -B tools/verify_gpu_command_save_evidence.py --run commandSave1
python -B tools/verify_gpu_historical_query_evidence.py --run history1
python -B tools/verify_gpu_completion_failure_evidence.py --run completionFailure1
python -B tools/verify_gpu_completion_response_loss_evidence.py --run delivery1
```

本次上述原始输出分别见 docs/67–70；对应命令本轮实际再次执行并通过。哈希、像素/文件差异及作用域以各数据集为准，不合并成一个没有定义的总通过率。

## 下一张执行卡：C02 最小写入口

只围绕一条明确输入/单源/单滤镜路径整合：可信会话 → 真正绑定来源 → 严格接纳 → 实际 GPU 参数更新 → 结果/保存观察。优先将实验代理和文件启动器假设列为字段来源，逐项用现有真实身份/会话探针替换；复用现有 proof/publisher，不重做 C01 持久化系统。

第一张 C02 卡先定义整合接缝、字段归属与 pre-mutation 检查位置，选择一个可运行的最小切片，证明错误目标/过期 revision/blocked 请求不能触发 update；不在同一张卡同时实现预览或所有并发故障。CR12 真正在途变化、CR16 临时观察不可用保持为 C02 已列退出条件，不能用现有请求不匹配/进程退出测试替代。

C02 必须验证的仍是原型自身最小可信写路径，不要求本轮完成生产账号体系。全局写许可必须由执行端守卫，不可由接收 gate 的 blocked 字符串替代。无正式审批前不进入客户安装或产品大规模实现。

## 状态规则

- 工作组当前状态改为 prototype_ready_for_integration：满足 C02 技术前置，结束 C01 专项故障扩展。
- C01 正式签收仍待 C02 统一真实入口整合后的 C05 双版本复验；正式 18 项 CSV 均保留 planned。
- C02/C03/C04/C05 退出条件不变；P4 仍进行中、未通过。P2 未关闭问题不隐藏，也不因本轮提升相机/色彩支持等级。

当前快照为 [工作组](../review/p4-closeout-worklist-cr11-review-2026-11-30.csv)与[命令矩阵](../review/p4-closeout-command-evidence-cr11-review-2026-11-30.csv)，旧文件保留。未提交、推送、安装，未操作客户 OBS。

## 2026-11-30 更新：C02 接缝与 S1 原生守卫

明确15项字段来源及执行前检查，区分传输session与P3持久场次、响应blocked与实际守卫。S1两端各20用例，仅2次原生夹具许可正例update，18次无变更；GPU产品ID存settings且不同于OBS滤镜uuid。独立核验和16项回归通过，见 [设计](72-c02-write-seam-and-field-ownership.md)与[结果](73-c02-native-write-guard-results.md)。新CSV为c02-s1快照，C02仍partial_evidence、正式18项仍planned。下一张仅S2真实前端/安装/产品实例绑定观察接GPU，不宣称会话鉴权、CR12/CR16或P4已通过。
