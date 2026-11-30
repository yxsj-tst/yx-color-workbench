# F03-02：运行中失效与真实读取恢复

2026-11-30。F03范围内的原生队列、实时输入身份/事件代际、实际读取失败及恢复验证已完成。CR12/16可进入统一复核，F03状态为reviewed_pending_F06；不是产品协议发布、相机全链路认证或P4通过。

本轮最终固定原型在OBS 30.0.0 / 33.0.3各运行：4个运行时场景进程、25组像素读回；同一二进制再运行11个历史/严格响应回归进程、70组像素读回。每版合计15个正常退出、95组first/repeat像素对、4次明确原生settings更新。故障负例未增加更新；RGB误差最大1码值，alpha误差0。

## 新增原生行为

入口：tools/f03_runtime_gpu_probe.cpp / f03_runtime_control.inc / f03_runtime_ledger.inc / f03_runtime_pipe.inc；实际消费者为f03_runtime_client.py / f03_runtime_response_codec.py。旧F02及F03-01代码、计划和证据保留。

1. 已核实对端和会话的有界传输帧进入native UI owner队列，原始请求与入队时实际输入签名保持不变。严格JSON、命令去重和写入接纳在owner出队时执行；入队不代表accepted。没有把测试控制或授权字段加到请求体。
2. 新写在首次obs_source_update前重读安装/登记来源，重验实际目标、滤镜、输入实例、代际、revision和单次许可。首次权威变更记录为first_authoritative_mutation，GPU绘制与保存仍在之后独立验证。
3. 输入签名来自实际场景输入的UUID、源类型、宽高与color space。另连接原生item_add/item_remove事件维护原子事件代际，并观察当前目标变化；输入换走又换回仍会推进代际。普通每帧内容变化不作为输入身份变化。
4. 观测到目标/输入/来源读取失效后，本进程的撤销状态保持关闭；恢复读取或恢复相同输入不清除撤销。仅受信启动策略的初次实验授权可以授写，去掉ordinal=4的再次授予路径；后续第3、第4连接均不授写。
5. 当前观察读取失败与已知执行结果独立：native可以保留已核实的原执行回执，但不发当前observed字段；消费端明确observed=null，不取0或缓存观察补位。

[实现作用域profile](../review/f03-runtime-invalidation-v0-lab.json)与[场景表](../review/f03-runtime-acceptance-v0-lab.csv)是本轮实验记录，不修改四份冻结领域契约。单写者范围仍为本地控制管道/native owner，不是锁住所有外部OBS API或第三方插件写入。

## 原生响应v3边界

schema=`yx-color-workbench.native-response.v3-lab`、version=3。与既有统一command-result.v0-draft分层，不把本次实验称为正式产品协议。

新增request_binding_generation明确回显请求帧的代际；binding_generation为当前原生代际。客户端核实回显与实际发出的帧一致，当前代际不得回退；代际变化不能附带写许可。这样，合法失效回复能被消费为拒绝/未知及空观察，而不是因响应代际变化就误用旧状态。

当前观察可用才要求当前GPU捕获建立对应正例；观察不可用时不构造observed。私有GPU读回是独立举证路径，不能把它冒充身份来源完整的当前观察。历史已知执行的result仍来自匹配的原生回执，不从last_verified复制。错误目标/摘要的query_rejected继续使用最小无状态封套，新增的代际回显也严格校验。

## 三个实际失效场景

| 场景 | 实际触发 | 运行结果 |
|---|---|---|
| R01 目标变化 / CR12 | 合法新写已入队，私有宿主调用真实frontend切换当前场景，随后owner出队 | target_changed；首次update为0；当前观察不可用，不返回旧目标观察。恢复原场景后仍禁止新写。 |
| R02 输入替换并恢复 / CR12 | 合法新写已入队，真实移除场景item、添加新的同格式合成输入实例，再恢复原输入，之后才出队 | 事件代际0→2→4；最终UUID/签名与入队时相同，但旧写仍write_revoked、首次update为0。恢复后的当前revision=0可重新观察，但不授写。 |
| R03 实际读取失败 / CR16 | 先执行A并取得有效当前观察；Windows独占句柄锁住私有registry.json，native实际JSON读取返回null；随后释放句柄 | 系统探测为ERROR_SHARING_VIOLATION(32)，native记录registry=null；查询保留A的accepted/pending/result revision=1，同时observed=null。释放后可重新观察revision=1，新写与重连仍被拒绝。 |

三个场景使用真实OBS对象/真实OS读取失败，不修改响应字典模拟，也不使用请求自带的availability或“允许执行”标记。暂停、切换和恢复由私有宿主目录控制，不进入产品或wire授权接口。

R02保持像素、格式、目标滤镜，改变真实输入实例；本轮不声称完成Sony/Magewell解释热变更。R03读取故障限定为绑定来源文件，**不是所有GPU读取、采集卡断连或设备损坏**。失败期间额外的私有GPU读回仍证明A画面与参数未改变；它不抹掉当前绑定观察不可用这一事实。

独立复核器读取原始57字节请求头、原始响应bytes、native事件顺序、场景JSON、输入签名与逐帧像素文件。核对入队→实际目标/输入变化→出队→拒绝；R02的两次真实输入转换都位于出队前且有原生事件代际；R01/R02没有first_authoritative_mutation。正常A执行则明确位于出队与响应之间。

## 单写者与受影响路径回归

本轮4个场景每个都重连到第3、第4连接：握手许可均为false，8次重连新写/版均拒绝。单实例CreateNamedPipe和登录DACL构造与F03-01逐字一致；旧版每端4次竞争连接ERROR_PIPE_BUSY证据按 [复用审计](../review/f03-single-writer-evidence-reuse-2026-11-30.json)保留，不计作本轮新v3上的竞争运行。它不替代本轮实际失效、读取失败及重连证据。

同一最终v3二进制上复验了F02受影响路径：历史A已确认/当前B分离、无pin保持未知、13项错误查询数据边界及之后正常查询、5类未知版本/缺字段/矛盾字段/错请求ID/重复键响应失败关闭。各11个进程、70组像素对通过；保存证明未变、历史查询零重放。

已有共享codec/分发/Win32身份/恢复服务回归分别9项（27个负例）、16项、4项、15项通过。它们是既有组件回归，不声称全部27个负例都在新v3管道注入过。完成记录发布/丢响应等其他受影响路径仍按F06定向复验，不以本轮回归代签。

## 版本与原始证据

最终DLL SHA256：4e4a41eb5058d7885a95036c5c3f38135abec716b09e72e5fb57ffbb38b60de1。

- runtime：review/runtime-private/f03-runtime-cases-{30,33}-r3/。
- 同二进制历史/响应回归：review/runtime-private/f03-runtime-regression-{30,33}-f3/。
- 每个result.json固定源码、加载DLL、OBS/frontend DLL、输入/effect及运行文件hash；[本轮pin](../review/f03-02-evidence-pins-2026-11-30.json)另固定复核器、manifest和输出。

开发r1的测试管道路径转义错误导致未连接，测试宿主经核实PID/创建身份/主窗口后用正常WM_CLOSE关闭，没有强杀；该轮不计成功。r2是事件代际与ABA补强前的开发二进制，不作为最终证据。日志及场景文件保留，范围说明见 [开发运行记录](../review/f03-development-runs-2026-11-30.json)。

## 可粘贴验收命令与输出原文

```powershell
Set-Location D:/Users/Administrator/Documents/yx-color-workbench
python tools/verify_f03_runtime_evidence.py --run r3
python tools/verify_f03_response_regression.py --run f3
python -B -m unittest discover -s tools -p test_command_result_codec.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B -m unittest discover -s tools -p test_windows_pipe_identity.py
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
```

[全部实际输出原文](../review/f03-02-verification-2026-11-30.txt)均exit_code=0。本轮运行时结果原文：

```text
f03_evidence: obs=30, normal_exits=4/4, queued_target_change_rejected=True, input_ABA_rejected=True, real_provenance_read_failure_null=True, known_result_preserved=True, recovery_and_reconnect_regrant=0, actual_updates=2, pixel_captures=25/25, cpu_rgb_error=1, alpha_error=0
f03_evidence: obs=33, normal_exits=4/4, queued_target_change_rejected=True, input_ABA_rejected=True, real_provenance_read_failure_null=True, known_result_preserved=True, recovery_and_reconnect_regrant=0, actual_updates=2, pixel_captures=25/25, cpu_rgb_error=1, alpha_error=0
scope=single_UI_owner_controlled_SDR_input_identity_epoch_and_real_binding_provenance_read_failure; camera_hotplug_general_external_writers_preview_performance_and_P4_signoff=unverified
```

构建/部署/运行已实际完成。重新运行时NEW_RUNTIME_ID和NEW_REGRESSION_ID都应换成未使用的字母数字标签，不覆盖历史目录；下列命令会启动私有宿主：

```powershell
./tools/build_f03_runtime_gpu_probe.ps1
python tools/run_f03_runtime_probe.py --version 30 --run NEW_RUNTIME_ID
python tools/run_f03_runtime_probe.py --version 33 --run NEW_RUNTIME_ID
python tools/verify_f03_runtime_evidence.py --run NEW_RUNTIME_ID
python tools/run_f03_response_regression.py --version 30 --run NEW_REGRESSION_ID
python tools/run_f03_response_regression.py --version 33 --run NEW_REGRESSION_ID
python tools/verify_f03_response_regression.py --run NEW_REGRESSION_ID
```

## 进度与下一步

最新 [18项命令审查快照](../review/p4-finite-command-audit-after-f03-2026-11-30.csv)为18项ready_for_consolidated_review、0项execution_gap，正式仍全部planned。这个计数仅属于命令结果/安全用例，不是P4总完成度，不能由此说“P4完成”。F01–F03的范围证据仍待F06固定最终版本、复核受影响路径与负责人签收。

[六包导航](../review/p4-finite-closeout-work-after-f03-2026-11-30.csv)下一步为F04：先固定最小帧身份/处理阶段/尺寸/帧代号和生命周期，选择一条候选通路接独立窗口，验证无帧/旧帧/重连，以及关预览/控制窗口不复位OBS参数。F05仍须先明确预算和通过线再做连续4K60测量，F06仍须统一审查签收；没有增加Gate，也没有省略预览或性能。

本轮只覆盖本地受信启动、单UI owner及受控SDR输入身份，未认证所有外部直接写入、完整相机热插拔、真实HLG/Log/现场颜色、独立预览、4K60性能、断电耐久或生产授权。P2/P4/P5–P7未自动通过。未提交、推送、安装，未操作客户OBS。
