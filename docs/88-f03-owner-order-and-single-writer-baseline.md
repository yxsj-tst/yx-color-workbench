# F03-01：owner顺序与单写者基线

2026-11-30。本卡是F03的第一步：固定权威写入顺序、查清当前缺口，实际验证单实例管道竞争。没有把CR12/16标为完成，未实现运行时队列/输入代际/读取恢复的新版本。

## 当前执行顺序与缺口

当前原生入口是 Windows frontend UI owner。严格帧/请求解析、受信对端身份、绑定/代际/revision检查和obs_source_update均在该owner路径，视频owner稍后执行gpu_update/render。**首次权威参数变更是obs_source_update，不是GPU绘制、客户端收到响应或保存完成。** 后续GPU与保存证明仍是独立步骤。

当前代码有UI线程检查、单次许可消费、场景集合generation、真实源/滤镜重查、revision比对、单实例命名管道。[源码审计](../review/f03-01-owner-sequence-source-audit-2026-11-30.json)固定六份源码哈希，7个代码存在性检查仅为静态事实，不是运行中失效证明。

具体缺口：

- trusted_input_hash来自启动方策略；合成源尺寸17×9、纹理与解释固定。没有运行中的输入身份/解释代际观察，也没有在首次settings变更前重验该代际。携带错误请求摘要不是替代。
- 当前请求直接在轮询owner内dispatch，未提供“已排队而未首次写入”的可观察边界；必须在真实owner路径受控暂停，再让真实目标/输入失效。
- current_revision不可用时可返回-1，但当前capture与客户端仍要求正例捕获成功，不能凭旧代码宣称已支持正常observed=null的实际读取失败。
- 当前实验允许受信启动策略在特定连接序号授予许可（含ordinal=4）；这不是生产重新授权。后续失效撤销必须先于该实验授予逻辑，读取恢复/重连不得重新获得写许可。
- 单实例管道只限制本实验控制通道；不是对外部OBS API、其他插件或未来跨进程任意写入的通用锁。

## 本卡固定的顺序

机器卡：[f03-owner-sequence-v0-lab-plan.json](../review/f03-owner-sequence-v0-lab-plan.json)。这是后续原型实现计划，不更改四份冻结契约，也不声称以下新增步骤均已实现。

| 顺序 | owner与规则 |
|---|---|
| 1 接收 | 验证真实对端、会话、帧与严格请求；客户端的role/ready/availability不提供权威。 |
| 2 对账或准备 | 已有命令回执只做去重/查询，不重新执行；新写请求形成不可变请求及目标/输入代际票据。 |
| 3 等待 | 由native owner持有待执行请求；测试暂停点仅受私有宿主控制，不从请求体接受“允许执行”或“失效”标记。 |
| 4 失效 | 实际目标/输入代际变化或绑定来源读取失败先撤销写许可；保留原OBS参数和已知执行事实。 |
| 5 最后重验 | owner重新验证对端存活、会话/许可、完整实际绑定、实时输入身份代际和expected_revision；不能只重复比较两个请求字段。 |
| 6 首次变更 | 在该owner串行路径消费一次明确许可并obs_source_update；重验与调用间不泵事件、不await、不重入。 |
| 7 结果 | GPU验证、当前观察、保存完成分别归属；失败/未知不自动重放；读取恢复、重连、committed均不授写。 |

控制侧声明单写者：一个native owner、一个管道实例、一个活跃写租约；竞争者不排队抢写或隐式接管。不是未来多写者合并设计。外部编辑不自动合并，发现身份/代际/revision失配即失效；本卡尚未验证外部写矩阵。

## 已实际完成：竞争连接实验

使用F02-02已固定DLL A76981107830723965BA733301C6A3E3DCDE0922A3FF4EE5FA8BD113D7B03857，native/client源码未改。本卡只新增测试驱动run_f03_owner_sequence_probe.py与独立复核器verify_f03_owner_sequence_evidence.py。私有宿主启动前检查其未运行，按hash部署该DLL；没有另建或宣称新的原生二进制版本。

在writer A及writer B各自持有已核实的可写连接、尚未发送写请求时，分别尝试：

1. 同一进程/同一身份的第二次CreateFile连接。
2. 独立Python进程、同一登录身份的连接。

每次真实Win32调用均返回无效句柄、错误231（ERROR_PIPE_BUSY）；两阶段共4次/版。独立进程记录自己的kernel身份，PID与原写入者不同；同进程竞争也被拒绝，不能仅用“子进程未授权”解释结果。随后原写入者正常完成A/B，各仅一次实际update。native已核实连接仍只有原两次握手，竞争者没有增加session_request或更新，也未夺走原许可。

双端各11个私有OBS进程正常退出，沿用完整F02回归路径各70组first/repeat像素读回；最大RGB误差1码值、alpha误差0，历史A结果revision=1与当前B观察revision=2分离，A证明不变；13项查询边界与5类响应破坏仍通过。重复完整驱动是本次新增竞争点的回归覆盖，不是增加P4完成百分比。

原始证据在忽略提交的 review/runtime-private/f03-owner-sequence-{30,33}-s1/；writer/contenders.json及writer_B/contenders.json记录竞争调用、错误码、身份与原owner握手。manifest固定运行文件和源码，[证据pin](../review/f03-01-evidence-pins-2026-11-30.json)固定manifest/复核器/输出。

## 接下来的最小运行时场景

这三项分别归现有CR12/16，不新增验收条件，不展开相机热插拔或故障穷举。

| 场景 | 实际变化与判据 |
|---|---|
| R01 / CR12 | 请求已排队后实际切换当前目标，首次update前由owner重验；旧请求不得写到旧目标或新目标，若已开始则保留未知及查回路径。 |
| R02 / CR12 | 保持目标滤镜与像素/格式，替换受控SDR场景中的输入实例；native观察实际输入身份变化并推进输入代际，旧票据不得写。不是修改请求里的输入hash，也不把每帧普通内容变化当输入解释变化。 |
| R03 / CR16 | 对私有绑定来源文件持有Windows独占句柄，使native真实读取失败，随后释放；不得只改availability布尔值或响应字典。要求observed=null、保留OBS参数及已知执行，恢复观察仍blocked。作用域仅真实绑定来源读取失败，不扩大为所有GPU/采集设备故障。 |

F03-02先实现最小owner队列、实时输入身份代际与失效撤销，再运行这三项。计划中的具体实现需记录实际调用/失败点与源码；若拟定实验未触发真实失败，不能按计划直接签收。无需做完整相机SDK或正式生产角色系统。

## 可粘贴验收命令与实际输出

```powershell
Set-Location D:/Users/Administrator/Documents/yx-color-workbench
python tools/verify_f03_owner_sequence_evidence.py --run s1
python tools/verify_c02_query_boundary_evidence.py --run q1
```

[全部输出原文](../review/f03-01-verification-2026-11-30.txt)均exit_code=0。本卡输出：

```text
history_evidence: obs=30, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, competing_connections_busy=4/4, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
history_evidence: obs=33, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, competing_connections_busy=4/4, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
scope=one_persistent_confirmed_A_after_one_newer_B_current_native_path; runtime_races_transient_reads_and_P4_completion=unverified
```

若重新运行，NEW_RUN_ID须换全新字母数字标识，不覆盖s1；以下会启动私有宿主：

```powershell
python tools/run_f03_owner_sequence_probe.py --version 30 --run NEW_RUN_ID
python tools/run_f03_owner_sequence_probe.py --version 33 --run NEW_RUN_ID
python tools/verify_f03_owner_sequence_evidence.py --run NEW_RUN_ID
```

## 当前进度

F03-01顺序卡与单通道竞争基线已完成；F03整体未完成。最新 [18项快照](../review/p4-finite-command-audit-after-f03-01-2026-11-30.csv)仍为16项可统一复核、2项执行缺口（CR12/16），18项正式均planned。[六包导航](../review/p4-finite-closeout-work-after-f03-01-2026-11-30.csv)保留六包定义、依赖及出口；下一张只做F03-02所列运行时缺口，不添加新的Gate。

本卡未测实际在途失效、读取失败/恢复、相机链路、独立预览或4K60性能；未批准P4/P5–P7。未提交、推送、安装，未操作客户OBS。


## 2026-11-30 更新：F03-02

[运行中失效与真实读取恢复](89-f03-runtime-invalidation-and-read-recovery.md)记录owner队列、输入事件代际与实际文件共享冲突的双端证据。CR12/16在声明的受控SDR/绑定来源读取范围转为可统一复核；18条命令用例均有范围证据、正式仍planned，P4未通过。实际入队为已核实传输的不可变原始帧，严格JSON/写接纳在owner出队执行，入队不代表accepted。下一张F04最小独立预览，F05/F06仍保留；历史计划与原结论不改写。
