# F02-01：版本化原生响应与真实客户端严格消费

2026-11-30。范围：六包清单 F02 第一张执行卡；新项目的隔离原型，不是产品协议发布或 P4 签收。

本轮把原生响应版本、原始字节解析与结果投影接到实际 Windows 命名管道客户端。最终固定版本在 OBS 30.0.0 / 33.0.3 各运行11个私有进程、44组跨帧像素读回。每版五类坏响应均拒绝、清当前结果、关连接且阻止后续发送；每版仅 A/B 两次实际 settings 更新。历史 A 的结果 revision=1 与当前 B 的观察 revision=2 保持分离，完成证明未改变。

## 原生字段与消费边界

封套 schema=`yx-color-workbench.native-response.v1-lab`、version=1。与既有 command-result.v0-draft 分层：前者是本轮 native 实验响应，后者是既有严格结果接口。未知版本不猜测兼容，不修改四份冻结领域契约。

| 字段 | 权威来源与消费规则 |
|---|---|
| kind / schema / version | 原生 owner 区分 hello 与 command，精确版本及字段集合 |
| request_id / command_id / request_hash | 原生解析得到；消费端关联正在等待的请求、命令和语义摘要 |
| server_incarnation / connection_session_id / binding_generation / request_index | 原生会话/代际/序号；与已验证握手及本连接顺序一致 |
| bound_binding / input_semantics_hash | 原生 resolver 的安装/上下文/真实源/滤镜绑定及宿主固定输入摘要；与独立启动器期望比较，不从请求补造 verified observation |
| observation_available / observed_* / observation_id | 原生当前状态、状态摘要及独立观察ID；按可用标记决定字段是否必须存在 |
| receipt | 原命令结果及执行/持久性/GPU证明作用域；不可用当前观察覆盖原结果 |
| write_permit | 原生实验宿主策略独立管理；本结果消费 profile 的 write_gate 始终 blocked，不从 committed 授予写许可 |

客户端从 ReadFile 的原始 bytes 开始处理：UTF-8、长度上限、重复键、固定字段/类型、UUID、摘要、版本、连接关联、状态关系和结果/观察一致性。重复键在构造 dict 前拒绝。没有给旧 json.loads 之后的数据补一个形式上的校验。

实际映射：executed/known_receipt → accepted/pending；固定原结果证明匹配 → committed/confirmed，作用域仅 process_restart_readback；saved_candidate 即使带 receipt/current_loaded_state 也保持 unknown、result=null。历史 A committed 可同时返回当前 B observed。缺 pin 的历史结果保持 unknown。查询拒绝不等于原命令执行 rejected。保存确认不产生画面批准或交付事实。

本轮改动入口：tools/native_response_codec.py、tools/c02_strict_response_client.py；独立 native 变体使用 c02_versioned_response_gpu_probe.cpp / c02_versioned_request_ledger.inc / c02_versioned_response_pipe.inc。历史实验文件未覆盖。发送/读取发生传输错误同样关闭消费门禁；本轮未额外注入真实 WriteFile 失败。

## 实际异常注入

异常由私有原生宿主在第二条合法 query 的序列化响应上注入，经真实管道读取。每个阶段第一条正常 query 已返回 committed A、observed B，再观察坏响应后处理，避免用空状态假装“清空成功”。

| 注入 | 原始响应检查 | 消费结果 |
|---|---|---|
| unknown_version | version=999 | 拒绝 |
| missing_field | 缺 observation_available | 拒绝 |
| contradictory_receipt | confirmed 却 scope=none | 拒绝 |
| wrong_request_id | 与等待请求的 request_id 不符 | 拒绝 |
| duplicate_key | 同层两个 version 键 | 拒绝 |

五项均：当前 outcome=unknown、result=null、observed=null、write_gate=blocked、连接关闭、历史 last_verified 保留但不冒充本次成功。再用同一 poisoned client 发送写请求在 WriteFile 前被拒绝。原生事件只有两条请求、零更新；第三条写请求没有到达宿主。独立离线复核检查坏响应实际字节及该故障特征、两条原生请求、正常退出、像素、journal、证明与文件哈希，不只看客户端打印“通过”。

正常六阶段：writer A、无完成证明重载、完成证明匹配重载、较新 B 编辑、A结果/B观察重载、缺 A pin。故障五阶段只读加载 B，检查 A 后注入。最终 v3 每版11个进程、44组first/repeat像素对、两次实际更新；只读更新为零，RGB误差最大1码值、alpha误差0。部署DLL SHA256：59C4416A6AC8C0F5EA4F64FC488BB1E598729F2140B020E6E635512FE7DC917B。

v1/v2 是客户端收紧前的开发运行，正式本轮证据固定为 v3。两版使用同一原生二进制与同一客户端源码；原始字节、native事件、场景文件、GPU读回和版本pin位于忽略提交的 review/runtime-private/c02-versioned-response-gpu-{30,33}-v3/。manifest逐项固定源码和产物；[本轮证据pin](../review/f02-01-evidence-pins-2026-11-30.json)另固定离线复核器与manifest。

## 可粘贴的验收命令与原文

仓库目录：D:/Users/Administrator/Documents/yx-color-workbench。

```powershell
Set-Location D:/Users/Administrator/Documents/yx-color-workbench
python tools/verify_c02_versioned_response_evidence.py --run v3
python tools/verify_c02_historical_command_evidence.py --run hist4
python -B -m unittest discover -s tools -p test_command_result_codec.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B -m unittest discover -s tools -p test_windows_pipe_identity.py
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
```

全部实际输出原文在 [verification记录](../review/f02-01-verification-2026-11-30.txt)，均 exit_code=0。新链路输出：

```text
history_evidence: obs=30, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=44/44, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
history_evidence: obs=33, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=44/44, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
scope=one_persistent_confirmed_A_after_one_newer_B_current_native_path; wrong_target_query_privacy_runtime_races_and_P4_completion=unverified
```

已有结果codec 9项（27个负例）、请求分发16项、Windows身份4项、恢复服务15项通过；旧 hist4 双端产物离线复核仍通过。没有把旧实验算作本轮新运行。

需要重建/新跑时，以下会启动私有宿主，RUN 必须换成全新字母数字标识，不能覆盖历史目录：

```powershell
./tools/build_c02_versioned_response_gpu_probe.ps1
python tools/run_c02_versioned_response_gpu_probe.py --version 30 --run NEW_RUN_ID
python tools/run_c02_versioned_response_gpu_probe.py --version 33 --run NEW_RUN_ID
python tools/verify_c02_versioned_response_evidence.py --run NEW_RUN_ID
```

## 进度与未验证范围

CR13/14的本卡范围证据转 ready_for_consolidated_review，未自动 passed；18条正式状态仍全是 planned。最新 [18项快照](../review/p4-finite-command-audit-after-f02-01-2026-11-30.csv) 为14项可统一复核、4项执行缺口。新的 [六包导航](../review/p4-finite-closeout-work-after-f02-01-2026-11-30.csv) 保持既定任务与依赖，不新增Gate。F01仍待F02/F06统一签收。

已知查询隐私缺口仍存在：客户端将拒绝查询中的观察丢弃，不等于原生没有在原始响应泄漏数据。本轮没有声称 CR04/18 关闭。下一张 F02-02 专门检查错误目标/摘要 query 的原生回执及观察边界，并归并 CR03/15。CR12/16留在 F03。

本轮仅固定17×9合成输入、实验 gain 与单历史 A/较新 B；不证明真实相机输入、现场颜色、4K60实时性能、正式预览/账号/审批UI、断电耐久、通用历史迁移或产品完整协议。C01已知执行但发布失败的保留结果证据仍属原owner，不能用saved_candidate替代；受新封套影响路径在F06定向复验。P2/P4/P5–P7未因此自动通过。未提交、推送或安装，未操作客户OBS。


## 2026-11-30 更新：F02-02

[查询数据边界与接纳证据收口](87-f02-query-boundary-and-admission-closeout.md)记录原生v2最小拒绝响应及双版本验证，解决本轮已知的错误目标/摘要查询观察泄漏。CR04/18转可统一复核；现16项可复核、2项执行缺口（CR12/16），18项正式仍planned。F02为reviewed_pending_F06，下一张F03先固定owner/代际/单写者顺序再做最小运行时失效与读取恢复。历史实验和冻结契约保留，P4未通过。
