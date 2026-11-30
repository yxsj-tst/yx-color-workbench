# C02-S3b 严格命令与原生进程内回执

2026-11-30。状态：受控 ASCII 请求→真实原生会话→唯一 submit→GPU→原生进程内回执/幂等查询隔离验证通过。不是持久完成记录、完整产品协议或 P4 签收。

## 本轮接入

新增 c02_native_command_gpu_probe.cpp、c02_native_command_pipe.inc、c02_strict_request_ledger.inc，保留 S3a 的内核对端核验、进程句柄存活检查、连接登记和现有 GPU submit。Python 仅准备夹具、发送原始请求与核验结果；实际参数变更、语义摘要和回执表均在原生宿主内。

传输使用独立实验 envelope：57 字节 header（8 字节 magic YXCS3B01、37 字节连接 UUID、uint64 generation、uint32 body length）＋原始 JSON body，最大 65536 字节；一次 named-pipe message 恰好容纳 header/body。旧 S3a 二进制载荷和既有只读协议不修改，不自动变成产品协议。

原生解析器直接消费原始 body，在 obs_data 会丢失重复键之前检查完整输入：拒绝解码后重复键、未知字段、类型错误、非整数、越界整数、尾随字节及非法编码；键转义后再检测重复。树深度≤8、节点≤256、每对象≤64 键、字符串≤1024 字节，保护实验解析边界。它实现本实验所需的 ASCII 字符/ASCII unicode 转义，不宣称完整 Unicode JSON 通用解析器或已完成所有模糊测试。

语义验证沿用 command_request_codec 的实验 schema、完整四元 binding、request_id、command_id、输入摘要、compatibility、revision、action/payload 形状。规范 UUID/小写 SHA256 和严格整数均检查；本轮仅执行 set_scratch、b=0、a∈{0,25,50,100}，分别映射测试 gain 0/0.25/0.5/1。restore_scratch 形状可验证，但明确 unsupported_action，不读取客户端资源路径。compatibility 的 no-render-v0 仍是既有 scratch 实验域标记，不代表本轮没有 GPU，也不是产品算法版本。

原生用 BCrypt SHA256 和与现有 Python codec 相同的排序/转义/整数规范生成摘要；排除 request_id/command_id，把作用域绑定与动作语义纳入 hash。测试将请求重新排序、增加空白、把键写成 unicode 转义、把 expected_revision=0 写成 -0，更换 request_id，原生仍识别同语义。

## 原生回执语义

回执表按“规范化完整目标身份＋command_id”索引，每项固定首次语义摘要。表只在原生进程内存在，最多 64 项，不通过淘汰旧项来允许重放。

- 新命令在实际唯一 submit 入口执行；此处继续检查会话许可、真实前端代际/安装/源/滤镜身份、revision，然后才调用 obs_source_update。
- 命令同 ID、同语义时返回旧回执，不再次进入 submit；重连后的已核实只读连接也可以查回本进程内的旧结果。
- 同 ID 不同语义或查询摘要不匹配返回 command_conflict，旧回执不变，不暴露为另一次成功。
- 查询无记录时返回 not_found，不因参数与当前画面相同就补造回执。not_found 只表示本进程未持有匹配证据，**不能解释成命令从未执行**。
- 回执 result_revision/result_value 与 observed_revision/observed_value 分开。查询 A 可以返回 revision 1 的历史结果，同时当前观察已是 B 的 revision 2。

新命令在变更前预留回执项，执行未获准就移除；只有实际更新并读到结果后，才成为可返回的已解析回执。代码对执行开始后的异常保留 execution_unknown/未解析项，后续不自动重放；这个故障路径本轮没有注入验证，仍属后续失败矩阵。未知不应被当作零变更或允许自动重试。

回执 execution_status=native_update_applied，GPU 核验单独记录 gpu_verified；只有实际读回成功才标 true。persistence_status 始终 unconfirmed，即使最终前端保存了集合并正常退出，也不据此宣布对应命令保存完成。未接 C01 证明链前没有 committed。

当前观察读取会重新核对当前上下文、scene UUID、产品滤镜唯一性/实例 ID；无法确认时不返回假定属于旧目标的当前值。外来进程的拒绝响应不读取或暴露当前参数/回执。跨 owner 的实际并发变化与临时不可读仍未据这些检查宣称完成。

## 验证结果

[31 请求执行卡](../review/c02-native-command-acceptance-v0-lab.csv)与[32 点像素卡](../review/c02-native-command-gpu-pixels-v0-lab.json)固定本轮范围。每端 5 个通过内核核实的会话，另 1 个同用户外来进程被拒绝。

可信启动方的实验 policy 明确预登记第 2、4 个核实连接各一次新许可；第 1、3、5 个连接默认只读。它不是自动从旧连接继承许可，也不是完整技师授权实现。

| 类别 | 实际结果 |
|---|---|
| 默认拒写、额外授权字段、错误目标身份 | 零 update，无成功回执 |
| 转义后重复键、布尔 payload、浮点 revision、非法 UTF-8 | invalid_request，零 update |
| 尾随字节、孤立 surrogate、嵌套重复键、负 revision、int64 溢出、NaN、过深对象、指数数字、数组 payload | invalid_request，零 update |
| 错误输入摘要、有效但未支持的 restore | 明确拒绝，无回执 |
| 新命令 A | 第一次实际更新，gain=0.5，revision=1 |
| A 的同语义重试、重连重试、只读查询 | 返回同一回执，零额外 update |
| A 同 ID 改 payload、query 摘要错误 | command_conflict，原回执保持 |
| 新命令 B | 第二次实际更新，gain=0.25，revision=2 |
| B 后查询 A | result_revision=1，observed_revision=2，零更新 |
| 查询不存在但语义等同当前画面的命令 | not_found，不补证 |
| 无新许可写 C、旧 connection_session_id | 拒绝，画面不变 |

合计每端只有 2 次实际 update、2 条进程内回执。baseline+31 请求共 32 点，每点 first/repeat 完全一致；29 组相邻不变性通过；A、B 两个正例画面确实改变。RGB 独立 CPU 参考最大误差 1 码值，alpha 误差 0，未改变阈值。

离线验证器独立解码原始 envelope 和请求，调用既有 Python codec 核对合法请求及语义 hash，核对全部回执一致性、历史结果/当前观察分离、真实 kernel identity/DACL、实际 DLL 路径与运行库/源码/effect/证据哈希。每点 update 回调次数严格等于总 update+初次创建，证明重试没有偷偷触发额外回调。所有已有集合 SHA256 未变，滤镜卸载前全部销毁，两端正常退出。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_native_command_gpu_probe.ps1
python -B tools/run_c02_native_command_gpu_probe.py --version 30 --run cmd3
python -B tools/run_c02_native_command_gpu_probe.py --version 33 --run cmd3
python -B tools/verify_c02_native_command_gpu_evidence.py --run cmd3
python -B tools/verify_c02_native_session_gpu_evidence.py --run ses3
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

cmd3 已保留；重新运行须用未使用标签，verify 使用对应新标签。只读复核现有证据不需要重建。构建覆盖本轮 DLL 后应重新生成对应哈希的双端证据，不能用旧 manifest 代替。

原始输出：

```text
native_command_run: obs=30, requests=31, actual_updates=2, verified_sessions=5, foreign_process_rejected=1, pixel_captures=32, normal_exit=True
native_command_run: obs=33, requests=31, actual_updates=2, verified_sessions=5, foreign_process_rejected=1, pixel_captures=32, normal_exit=True
native_command_evidence: obs=30, requests=31/31, actual_updates=2, volatile_receipts=2, semantic_hash_matches=True, reconnect_retry_updates=0, historical_result_revision=1, current_revision=2, pixels=32/32, unchanged_pairs=29/29, cpu_rgb_error=1, alpha_error=0
native_command_evidence: obs=33, requests=31/31, actual_updates=2, volatile_receipts=2, semantic_hash_matches=True, reconnect_retry_updates=0, historical_result_revision=1, current_revision=2, pixels=32/32, unchanged_pairs=29/29, cpu_rgb_error=1, alpha_error=0
scope=strict_ASCII_native_request_volatile_receipt_and_GPU_in_one_session_path; C01_durable_completion_full_roles_real_input_races_and_P4_completion=unverified
Ran 16 tests in 0.012s
OK
Ran 4 tests in 0.002s
OK
```

最终 DLL SHA256：e0bba1442676d422c49ba6fe97e97c5f1791487044b009594cbd6a6eb2b01e19。证据：review/runtime-private/c02-native-command-gpu-{30,33}-cmd3/result.json。cmd1 是初始 20 请求冒烟，cmd2 是扩展 31 请求复验，cmd3 为补强未知/当前观察处理后的最终代码证据；都保留，不覆盖旧记录。S3a ses3 的独立双端复核、16 项分发回归与 4 项身份测试仍通过。

## 下一张与缺口

下一张仅把现有 C01 保存完成证据关联到这些原生回执：先在同一会话/命令/目标身份/revision/状态摘要下区分“原生已更新”“已确认保存”和“未知”，再做正常保存/新进程重载正例。不得另建一个平行写接纳器，也不凭保存后参数相同补回执。

尚未整合正式 command-result codec 全部状态、持久回执/保存完成证据、完整服务绑定三元组与技师账号授权；本轮表在进程重启后消失，不证明跨重启幂等性。容量耗尽、hash/API 故障、实际执行后读取失败、接纳后断连、错误帧长度投递时序等还需故障注入。CR12 在途切换、CR16 临时观察不可用、统一身份故障矩阵和真实输入变化仍待。

当前只覆盖 17×9 RGBA8 不透明合成 SDR 与有限 scratch payload，不证明相机 HDR/Log/4K60、独立预览或性能。代码只部署私有测试 OBS，未连接或操作客户 OBS，未提交/推送或安装客户软件。C02 保持 partial_evidence，18 项正式命令验收仍 planned。


## 2026-11-30 更新：原生命令正常保存/重启关联

当前真实会话/命令/GPU回执已接 C01 正常保存证据，两端各三个原生进程、一次更新、两个只读重启零重放，见 [本轮记录](79-c02-native-command-save-restart-confirmation.md)。下一张仅当前入口完成证据缺失/不匹配；异常矩阵未整合完成，C02/P4 未通过、正式验收仍 planned。最新快照 review/p4-closeout-worklist-c02-s3c-2026-11-30.csv。
