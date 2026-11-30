# F02-02：查询数据边界与接纳证据收口

2026-11-30。F02第二张执行卡；从零项目隔离原型，未进入正式产品实现。

本轮修正原生查询拒绝响应中的观察泄漏：错误目标、错误请求摘要及未知命令仅返回最小关联/拒绝信息，原始管道字节不再带出回执、绑定、输入摘要或当前画面观察。客户端把本次 query 标为 rejected，原命令 outcome 保持 unknown，不推断原命令没有执行，不自动重发。

OBS 30.0.0 / 33.0.3 各11个私有进程正常退出；各13次显式查询边界用例和紧随其后的13次正常查询通过；每版70组GPU像素读回，原生实际更新仍只有A/B两次，只读更新为零。五类响应破坏保护继续通过。F02范围证据完成复核，状态为 reviewed_pending_F06，不是正式 passed。

## 缺口证据与修改

F02-01 v3 reader_after_B 的 conflicting_A_fingerprint 原始响应在 reason=command_conflict 时仍含 bound_binding、input_semantics_hash、observed_revision=2 等。旧客户端虽然丢弃这些观察，原生字节已经发出，不能称作修复。[边界审计](../review/f02-02-boundary-and-admission-audit-2026-11-30.json)固定旧文件hash及泄漏字段名，不修改旧证据。

新变体：tools/c02_query_boundary_gpu_probe.cpp、c02_query_boundary_ledger.inc、c02_query_boundary_pipe.inc；客户端为 c02_query_boundary_client.py 与 query_boundary_response_codec.py。新增独立 `yx-color-workbench.native-response.v2-lab` / version=2，旧v1代码、二进制和证据保留。四份冻结领域契约不变。

在原生严格验证请求后保存 query 判别信息；目标不符、摘要冲突、未知命令三个分支直接构造 kind=query_rejected 的独立最小响应。字段集合精确为：

```text
schema version kind request_id command_id reason
server_incarnation connection_session_id binding_generation request_index
observation_available=false
```

没有 receipt、request_hash、bound_binding、input_semantics_hash、observed_*、observation_id、updates、write_permit 或 capture_ok。关联字段属于已验证连接与当前请求，不是原命令已执行的证据。拒绝响应不复制对方回执或当前值，也不靠客户端删除字段来实现原生边界。

客户端验证版本、精确字段集合、类型、UUID、当前请求/命令、会话/代际/顺序；拒绝对象额外含状态字段也不属于合法形状。统一结果为 request_status=rejected、outcome/execution/persistence=unknown、scope=none、request_hash/result/observed=null、write_gate=blocked。合法拒绝不破坏连接，随后正常 query 可以成功。非拒绝响应继续严格验证原生结果/当前观察与持久性组合；坏字节仍关闭连接并阻止后续发送。

## 实际用例与独立复核

第一组在 A 的原生进程内回执存在、尚未保存确认时执行六项；第二组在重启加载历史 A 已确认、当前 B 未确认时执行七项：

| 用例 | A进程内 | A已确认/当前B |
|---|---|---|
| 分别替换 installation/context/source/filter 四个UUID | 4 | 4 |
| A expected_request_hash错误 | 1 | 1 |
| B expected_request_hash错误 | — | 1 |
| 未知 command_id | 1 | 1 |

共13项/版，每项之后发送新request_id的正常A查询；全部在同一连接恢复正常响应，不授予额外写权限。四个错误身份都只改变一个字段，摘要冲突使用不同于原命令的摘要；离线复核从实际57字节请求头后解码请求，不只相信测试标签。

独立复核还检查原始响应的精确字段集合、native事件、真实加载DLL路径与hash、进程/线程、未发生新增update、revision与像素、保存journal、A证明不变及既有场景文件保护hash。内部GPU捕获仍用于实验举证，但拒绝响应不把它暴露为观察。70组是first/repeat像素对，不是70个客户设备或4K性能样本。RGB误差最大1码值、alpha误差0。

新DLL SHA256：A76981107830723965BA733301C6A3E3DCDE0922A3FF4EE5FA8BD113D7B03857。运行证据固定为 review/runtime-private/c02-query-boundary-gpu-{30,33}-q1/，由各result.json固定源码、输入、产物与宿主版本；[证据pin](../review/f02-02-evidence-pins-2026-11-30.json)另固定manifest、复核器及输出。

## CR03 / CR15 的归并

CR03：新v2的只读新写请求仍由原生入口拒绝，settings更新为零；已执行A/B的状态及像素没有因拒绝或查询而回退。这只证明该请求没有首次变更，不宣称外部所有OBS状态永远不变。

CR15：当前原生 validate_request 与 cmd3 的严格函数逐字一致；dispatch除保存query判别位以外未改变接纳或执行逻辑。cmd3中额外角色/文件路径等权限字段拒绝的31请求双端证据离线复核仍通过；16项请求分发回归通过。权限仍来自原生受信策略、真实对端身份与绑定，不来自请求体。本轮没有重做完整生产角色系统，也没有把旧运行算成新v2上的全量故障矩阵。静态等价依据记录于边界审计，受最终版本影响部分在F06定向复验。

## 验收命令与实际输出

```powershell
Set-Location D:/Users/Administrator/Documents/yx-color-workbench
python tools/verify_c02_query_boundary_evidence.py --run q1
python tools/verify_c02_versioned_response_evidence.py --run v3
python tools/verify_c02_native_command_gpu_evidence.py --run cmd3
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B -m unittest discover -s tools -p test_command_result_codec.py
python -B -m unittest discover -s tools -p test_windows_pipe_identity.py
```

全部实际输出原文在 [verification记录](../review/f02-02-verification-2026-11-30.txt)，均exit_code=0。新链路输出原文：

```text
history_evidence: obs=30, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
history_evidence: obs=33, native_processes=11/11, actual_updates=2, readonly_updates=0, pixel_captures=70/70, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, privacy_queries_without_state=13/13, valid_after_rejection=13/13, corrupted_responses_rejected=5/5, poisoned_resends_blocked=5/5, cpu_rgb_error=1, alpha_error=0
scope=one_persistent_confirmed_A_after_one_newer_B_current_native_path; runtime_races_transient_reads_and_P4_completion=unverified
```

新二进制构建/部署/运行已完成。若需重新运行，NEW_RUN_ID须换全新的字母数字标识，不覆盖q1目录；这些命令会启动私有宿主：

```powershell
./tools/build_c02_query_boundary_gpu_probe.ps1
python tools/run_c02_query_boundary_gpu_probe.py --version 30 --run NEW_RUN_ID
python tools/run_c02_query_boundary_gpu_probe.py --version 33 --run NEW_RUN_ID
python tools/verify_c02_query_boundary_evidence.py --run NEW_RUN_ID
```

## 进度与剩余范围

CR04/18转 ready_for_consolidated_review；CR03/13/14/15归并当前证据，F02六条均待最终统一审查。最新 [18项快照](../review/p4-finite-command-audit-after-f02-2026-11-30.csv) 为16项可复核、2项执行缺口，18项正式仍全部planned。[六包导航](../review/p4-finite-closeout-work-after-f02-2026-11-30.csv) 保留六包依赖及既定出口，不新增Gate。F01/F02的保存、响应与拒绝证据仍待F06固定最终版本后签收。

下一张是F03：先写owner/代际/首次权威变更与单写者顺序卡，再做最小实际在途失效和临时读取失败/恢复（CR12/16）。独立预览F04、预先确认预算的4K60性能F05、统一签收F06仍未完成。

本轮边界限于已验证本地连接的合法query拒绝，不是跨账号/公网威胁模型或所有错误侧信道消除。17×9合成输入、固定实验gain不证明相机链路、现场颜色或实时预览性能。未测真实读取故障、输入热变更、断电耐久、通用历史迁移、完整产品角色/审批/交付。P4未通过，P2/P5–P7不自动放行。未提交、推送、安装，未操作客户OBS。


## 2026-11-30 更新：F03-01

[owner顺序与单写者基线](88-f03-owner-order-and-single-writer-baseline.md)记录顺序卡、现有缺口和双版本单实例管道竞争实验。每版4次竞争连接被拒绝；不能代替CR12在途变化或CR16实际读取失败，二者仍execution_gap，18项正式全planned。下一张F03-02实现最小owner队列/实时输入身份代际后运行既定3个场景；没有新增Gate。
