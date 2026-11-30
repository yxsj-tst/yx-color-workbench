# F01 证据归并与保存/批准/交付边界审查

2026-11-30。状态：F01 十条范围内证据与 CR17 策略已静态复核，可进入 F02；F01 仍待最终结果消费适配及 F06 固定版本统一签收，正式验收没有改成 passed。本轮没有新构建、部署、OBS 启动或运行时实验。

## 审查结论

F01 两处明确执行缺口（CR11 当前管道确认丢失重连、CR07 持久 A/较新 B 分离）已补。其余保存、未知、发布异常、重试/冲突和门禁证据归并为[十条索引](../review/f01-evidence-consolidation-2026-11-30.csv)。不再为 F01 添加同义故障变体；下一包进入 F02 的实际响应封套与消费失败关闭。

CR17 的有限结论是：现有协议/代码没有把保存、journal 或完成证明当作画面批准或客户交付证据；批准/交付规则由冻结领域契约明确要求独立事件。不是生产审批状态机已经实现或验收。

## CR17 的三层核对

1. 契约：checkpoint-undo-recovery.v0 的 unconfirmed_state_never_auto_becomes_approved=true；approved_checkpoint 仅来自 explicit_technician_confirmation；autosave_journal 永远不是批准证据；delivery_backup 由明确请求且来源于批准确认点。neutral-start-field-control.v0 只有 confirm_adjustment 转变才创建 approved_checkpoint。
2. 原生路径：当前 PeerSession 初始 permit=false；只有核实会话的受信 host policy 能准备许可，submit/失效/断连会消费或清空。journal.lookup_saved 只改变保存证明状态，pipe_reply 只输出结果，没有 approve/delivery 转变或从 save_confirmed 自动设置许可的分支。保存确认也不意味着应撤销本来独立有效的其他授权；两者分别归自己的 owner。
3. 已有产物：审查六个证据族、双版本原始运行阶段的286条原生回复，其中60条已确认保存的回复仍 write_permit=false；58条恢复/发布报告都 blocked、may_replay=false。回复没有批准/交付声明。临时目录内复制的证据不重复计数。可复查 manifest pin、组件版本与计数见[静态产物审查](../review/f01-policy-artifact-audit-2026-11-30.json)。

字段缺席只能说明“本条响应没有建立批准/交付证据”，不是生产客户端已经正确实现全部默认状态。它也不是抹掉另一个状态 owner 已有的合法批准事实。正式 UI/审批与客户交付功能仍按 P5–P7 开发验收。

## 结果映射：必要的区别

[概念投影表](../review/f01-result-policy-projection-2026-11-30.csv)不是可执行 Adapter，也没有更改原 result codec 或冻结契约。

| 当前证据 | 应保留的结论 | 不能据此推导 |
|---|---|---|
| 已核实原生新执行，尚无保存证明 | 已知执行、保存待确认 | 持久成功、批准、已交付 |
| saved_candidate 只有已加载 metadata 和当前像素 | 可观察到当前保存状态，原命令执行仍缺独立证明 | 仅凭 receipt 对象存在就认定执行 accepted |
| C01 _proof 已核实 writer/fresh reader，但完成记录缺失或发布异常 | unknown 中保留已知执行与原结果 | 零变更、可自动重放 |
| 匹配且受信 pin 固定的完整完成证明 | 指定 process_restart_readback 作用域的保存确认 | 断电耐久、画面批准、客户交付或新写许可 |
| 历史已确认 A，当前观察 B | 原结果 A 与当前 B 独立返回 | 用 B 覆盖 A 或重放 A 让画面回退 |
| not_found / historical_unconfirmed | 缺少当前请求对应证据，结果未知 | 从未执行、参数相同就是命令成功 |
| 身份/摘要不符的 query | 本次查询拒绝、原命令结果未知 | 把原命令本身判为 rejected 或泄露其他数据 |

特别保留一个容易误用的同名值：原生 saved_candidate 中的 saved_command_observed，与 C01 已验证 writer 执行后的 saved_command_observed，证据强度不同。消费端必须看证据来源、关联与状态组合，不能只按字符串或 GPU 当前帧标志升级成功。

## F01 的出口与版本边界

本轮归并的是现有作用域证据，不声称所有用例已经在一个最终二进制/消费者版本上重新统一验收：cmd3、save3/fault2/pub1/loss1、hist4 分属三种 pin 固定的实验二进制。hist4 使用 v1 journal 与逐条来源，先前保存/发布/断连实验多数是旧 v0 journal。

共享 publisher/请求语义/权限与 I/O 原语的证据可保留；journal/proof格式、响应字段和消费入口变化会影响的路径，必须在 F02 完成、最终版本固定后做针对性复验。旧独立 codec 证据不等于当前真实客户端已直接使用正式结果 codec。

因此：F01 状态为 reviewed_pending_F02_F06。CR17 转 ready_for_consolidated_review；18条现为12条可统一复核、6条执行缺口、0条未核对策略。六条执行缺口仍为 CR04/12/13/14/16/18，分别归既定 F02/F03，不新增 P4 条件。所有正式状态依然 planned。

## F02 第一张执行卡

下一次只做 F02-01：**版本化最小响应封套与真实消费入口严格校验**，主要关闭 CR13/CR14，不同时做完整界面或生产账号。

- 对当前 native response 与 command_result_codec 逐字段列差异，确定原生 owner 提供的身份、请求/命令关联、结果、当前观察及作用域，不能从客户端请求猜出 verified observation。
- 从原始响应 bytes 开始严格解析，避免 json.loads 提前丢失重复键；固定已知版本、必要字段/类型、状态关系与关联检查，区分握手与命令回复。
- 将概念投影落为实际 Adapter；无法建立原命令执行证据的候选保持未知，已知执行的发布异常保留原结果；批准/交付不从 commit 推导。
- 在实际客户端消费路径覆盖正常正例、未知版本、缺失字段、相互矛盾字段；拒绝后 blocked、不猜成功、不自动重发。新字段/状态必须有明确版本边界。

F02 第二张再复验错误目标/摘要查询边界（CR04/CR18）及归并已有 CR03/15 证据。当前已知查询隐私缺口不能因为本轮静态审查而隐藏，也不在 F01 再造一套修补方案。

## 本轮复核方式

没有新增运行时验收。静态脚本核对12个旧 manifest 与其源文件/运行文件哈希，按原始 runtime phase 读取286个回复，核对保存确认未授予写权限，审查58个非重放报告及冻结契约规则，形成带版本 pin 的记录。计数是旧产物复核量，不是新增测试或通过百分比。

数据一致性核验还检查：F01恰有10条且与原18条scenario/expected/主责任保持一致；六包依赖不变；12/6/0分类正确；四份冻结契约和原验收/旧证据快照 hash 不变；引用全部可解析。可粘贴命令及本轮实际输出保存于 review/f01-consolidation-static-check-2026-11-30.txt。

本轮没有完整产品审批 UI、交付状态机或新的性能/相机证据。未提交/推送/安装、未操作客户 OBS。P4/P7均未因此自动通过。


## 2026-11-30 更新：F02-01

版本化原生响应与真实客户端原始字节严格消费的范围内证据见 [F02-01结果](86-f02-versioned-response-strict-consumer.md)。CR13/14转为可统一复核；原18项现14项可复核、4项执行缺口（CR04/12/16/18），正式状态仍全部planned。下一张F02-02处理查询数据边界；P4未通过，不追加新的Gate。历史结论及旧快照保留。
