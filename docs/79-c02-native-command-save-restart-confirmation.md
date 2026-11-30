# 原生命令与 C01 保存确认：首条正常重启闭环

2026-11-30。状态：单命令、正常保存、真实前端新进程只读重载、C01 完成记录发布及再次原生查询确认已在两端通过。属于正常路径整合证据，C02/P4 未整体通过。

## 接上的部分

S3b 的回执只在内存里，不能因 OBS 最终保存或参数相同就升级为持久完成。旧 GPUCommandSaveService 使用早期私有源图格式和 OBS filter UUID 代理，不能直接套用本轮真实前端、独立产品 filter_instance_id。本轮不放宽旧服务判据，而是新增 native_command_save_service.py 作为当前证据格式 Adapter，复用 C01 已有 restore_recovery_service.publish_completion_record 独占发布器。

新增 c02_saved_command_gpu_probe.cpp、c02_saved_request_ledger.inc、c02_frontend_command_journal.inc、c02_saved_command_pipe.inc，在原生唯一 submit/GPU 路径之上保存命令关联：

- 真实 frontend save callback 把已经实际执行且 GPU 核验通过的原生回执写入自有模块 yx_c02_command_journal，包含原始请求、完整身份、语义摘要、结果 revision/value/状态摘要及原 writer PID/incarnation。
- 不为写 journal 再调用 obs_source_update；业务参数仍只由原有 submit 更新。save callback 不是完成确认。
- 新进程从真实 preload 读取 journal，只形成 saved_candidate，校验摘要、字段、输入语义和当前结果；不把磁盘上的自述当成原生执行回执，不从参数相同推导命令存在。
- 只读进程保存时保留实际加载的旧 journal，不把自己改写成 writer，不生成额外执行证据。查询/同命令重试均不重放。

本轮只支持单个最新命令对应当前结果。历史多个命令和较新状态的持久证明整合没有据此完成；旧 C01 历史结果专项证据仍保留。

## 三个独立原生进程

| 阶段 | 行为 | 实际更新 | 可返回的保存状态 |
|---|---|---:|---|
| writer | 核实会话后执行 A，gain=0.5、revision=1；正常关闭并保存真实集合 | 1 | unconfirmed |
| reader_unconfirmed | 真实新进程打开同一集合；查询 A、重试 A、错误摘要查询、同参数不存在命令查询 | 0 | saved_candidate / unconfirmed；无匹配证据不能确认 |
| reader_confirmed | C01 完成证据发布后，又一新进程只读打开集合；查询/重试 A、新命令拒写 | 0 | save_confirmed_process_restart，scope=process_restart_readback |

每端三个 PID 和 server incarnation 不同。两个 reader 都由启动策略明确设为 read_only，连第 2/4 连接的测试授权也被禁用；新命令被原生分发层 blocked_readonly。保存确认不会赋予写许可。

writer 保存前的像素、两个 reader 重载后的像素逐字节相同。单端 baseline 与 9 次请求形成 12 点读回，每点 first/repeat 一致；两个 reader 的 update 回调仅发生初次创建一次，没有命令重放。

## C01 证据如何确认

可信测试协调方对 writer/首个 reader 的正常退出、PID、真实原生事件、原始请求/回执、已保存集合及 journal、输入/effect、GPU 原始像素文件进行 pin。新 Adapter 核对：

1. 同一 installation/context/source/product instance 四元身份；产品 ID 不以 OBS filter UUID 替代。
2. 同一 command_id、既有 codec 语义摘要、input_semantics_hash 和完整原请求。
3. 实际原生 writer 只执行一次，reader 零执行；journal 的 writer PID/incarnation 与执行响应匹配。
4. 保存/重载的真实滤镜参数与回执结果一致；状态摘要绑定身份、输入、revision 和 value。
5. writer 与 fresh reader 的像素一致，独立 CPU 参考 RGB 误差≤1 码值、alpha=0。

首次 inspect 返回 unknown + saved_command_observed；文件不存在时不自动发布，不允许 replay。未授权 confirm 被拒绝，没有完成记录副作用。明确的可信协调方确认调用后，复用既有 NTFS 完整文件/独占发布器写入 completion.json；重复发布相同证明幂等，不改文件哈希。

第三个进程从启动方预先登记的 completion_pin 与固定 completion 路径读取证明，在原生端核对文件 SHA256、schema、完整身份、command/hash/input、结果与 scope；通过才返回保存确认。pin/路径来自可信宿主配置，客户端原始命令没有此类字段。证明由受信协调方提供，不宣称具备生产账号授权、签名或防同用户篡改能力。

已确认的返回仍区分 execution_status=saved_command_observed、persistence_status=save_confirmed_process_restart、persistence_scope=process_restart_readback。它表示已有原生执行/新进程读回关联证据，不表示当前进程重新执行，也不表示断电耐久。

## 验收命令与输出原文

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_saved_command_gpu_probe.ps1
python -B tools/run_c02_saved_command_gpu_probe.py --version 30 --run save3
python -B tools/run_c02_saved_command_gpu_probe.py --version 33 --run save3
python -B tools/verify_c02_saved_command_evidence.py --run save3
python -B tools/verify_c02_native_command_gpu_evidence.py --run cmd3
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

save3 已保留；新运行必须换未使用标签，verify 使用对应标签。只读核验不需重新构建；构建覆盖本轮 DLL 后应产生相应双端新证据。

```text
native_save_run: obs=30, native_processes=3, actual_updates=1, reader_updates=0, missing_completion_unknown=True, pinned_completion_query_confirmed=True, normal_exits=3
native_save_run: obs=33, native_processes=3, actual_updates=1, reader_updates=0, missing_completion_unknown=True, pinned_completion_query_confirmed=True, normal_exits=3
native_save_evidence: obs=30, native_processes=3/3, actual_updates=1, reader_updates=0, pixel_captures=12/12, restart_pixels_identical=True, missing_completion_unknown=True, native_pinned_confirmation=True, cpu_rgb_error=1, alpha_error=0
native_save_evidence: obs=33, native_processes=3/3, actual_updates=1, reader_updates=0, pixel_captures=12/12, restart_pixels_identical=True, missing_completion_unknown=True, native_pinned_confirmation=True, cpu_rgb_error=1, alpha_error=0
scope=one_native_command_normal_frontend_save_readonly_restart_C01_completion; crash_powerloss_full_durable_matrix_and_P4_completion=unverified
Ran 15 tests in 0.240s
OK
Ran 16 tests in 0.012s
OK
Ran 4 tests in 0.002s
OK
```

最终 DLL SHA256：d60a89071e963531fe2e79e5821aaec8c629fe708df783689110c2c375c45eff。最终证据 review/runtime-private/c02-saved-command-gpu-{30,33}-save3/result.json，包含原生三个阶段、C01 ticket/完成证明、报告及所有文件/源码/运行库/effect 哈希。save1 为首轮 OBS30 正常冒烟，save2 为加强进程和输入关联后的双端复验，save3 为显式返回 scope 的最终版本，旧目录全部保留。

独立离线验证器重新构造状态摘要/完成证明，校验三个进程真实事件和加载 DLL、原始帧/回执、journal、原生计数、逐帧 GPU 像素与已有集合哈希，不依赖新 Adapter 的 confirm 来宣布通过。S3b cmd3 两端 31 请求/32 像素证据仍通过；共用保存服务的 15 项、分发的 16 项、身份的 4 项回归通过。

## 进度与下一张

这次第一次把当前真实会话/命令/GPU 路径的正常保存与重启确认接上 C01，不再只是两套分离实验各自通过。但旧 C01 的保存失败、确认丢失等专项结果不能自动视为本整合入口已验证。

下一张只补当前入口的完成证据缺失/不匹配：明确区分“可观察到保存状态”与“命令保存已确认”，确保原生与 C01 都降未知/未确认、零重放、门禁不打开。现有正常路径保留作为正例。

本轮未验证实际保存失败、完成记录写入故障、错误 pin、证据篡改、非正常退出/断电、多个历史命令持久回执、CR12 在途目标变化或 CR16 临时读取失败。当前固定 17×9 RGBA8 不透明合成 SDR，不代表真实相机/HDR/Log/4K60、完整调色台或可现场交付。

仅部署并运行私有测试宿主，未提交/推送、未安装客户软件、未连接或操作客户 OBS。C01 正常路径已有整合证据，C02/P4 未整体通过，18 项正式命令验收保持 planned。


## 2026-11-30 更新：完成证据异常复验

当前链路已通过六种完成证据异常和恢复正例，两端各十进程/40点像素、读进程零更新，见 [本轮记录](80-c02-completion-evidence-missing-and-mismatch.md)。下一张仅完成记录发布失败；实际原保存失败、其余矩阵未关闭，C02/P4仍未通过。最新快照 review/p4-closeout-worklist-c02-completion-fault-2026-11-30.csv，正式验收保持 planned。
