# 当前原生链路：完成证据缺失与不匹配

2026-11-30。状态：六种异常与一个恢复正例在 OBS 30.0.0 / 33.0.3 通过；未关闭实际保存失败、发布失败等其余整合缺口，C02/P4 未整体通过。

## 本轮范围

复用上一轮真实原生写入→前端保存→只读重启→C01 完成证明链和同一个 DLL，没有改写原生守卫、渲染或旧正常服务。新增 run_c02_completion_fault_probe.py、独立离线核验器和[复验卡](../review/c02-completion-fault-acceptance-v0-lab.csv)，在本轮专属证据目录逐次准备故障文件；每次注入前上一个私有 OBS 都已正常退出。

另增 NativeCommandCompletionFaultService 报告 Adapter，继承既有正常服务的 _proof/confirm 和独占发布器，只细分 completion_missing、completion_invalid、completion_mismatch、completion_unavailable。证据文件存在却语法损坏时不再沿用“缺失”的原因。旧服务与旧证据原文保留；本轮未修改或重新解释旧正常运行。

每端先运行正常 writer、未确认 reader、已确认 reader，再运行七个新只读进程。整个序列仅 writer 实际更新一次，其他九个进程都零更新。每个故障 reader 查询原命令、重试原命令并尝试新命令：重试不重放，新命令 blocked_readonly，返回中 write_permit=false。

## 故障与预期的两层判断

| 场景 | 注入方式 | C01 判断 | 原生判断 |
|---|---|---|---|
| missing_file | 删除本轮已发布文件，仍登记原 pin | unknown / completion_missing | saved_candidate / unconfirmed |
| invalid_json | 写入不完整 JSON，登记该坏文件的新 SHA256 | unknown / completion_invalid | saved_candidate / unconfirmed |
| wrong_pin | 完整原文件不变，仅登记错误 pin | 文件仍可独立验证，save_confirmed_process_restart | saved_candidate / unconfirmed |
| wrong_command | 改 command_id，重新登记该文件 SHA256 | unknown / completion_mismatch | saved_candidate / unconfirmed |
| wrong_binding | 改产品 filter_instance_id，重新登记 SHA256 | unknown / completion_mismatch | saved_candidate / unconfirmed |
| wrong_result_hash | 改结果状态摘要，重新登记 SHA256 | unknown / completion_mismatch | saved_candidate / unconfirmed |
| restored_positive | 恢复完整原文件和原 pin | save_confirmed_process_restart | save_confirmed_process_restart |

损坏 JSON、命令/目标/结果不匹配都使用与实际文件相符的新 pin，证明原生端在通过文件 SHA256 后仍检查解析和语义，不能只把结果归因于文件哈希不匹配。wrong_pin 特意保留完好的文件：C01 不应因为另外一层配置错了就把有效证明说成坏文件，原生端也不能忽略自己的信任 pin 而确认。

前六种异常的原生保存状态均未确认、scope=none。两层仍保留 saved_command_observed 与原结果 revision=1/value=11/状态摘要；may_replay=false、门禁关闭。不能把保存证据缺失等同于“没有执行过”或清空已知结果。

恢复正例证明不是“全部拒绝”的空实现；确认成功依然不赋予写权限。每个测试进程退出后核对注入文件哈希未被查询/重试/关闭流程改写。末尾原始完成证明恢复，所有注入前的坏文件快照保存在各阶段 completion-at-start.bin，不污染其他运行目录。

## 证据与核验

最终 fault2：每端七场景、十个独立原生进程、40 点 GPU 读回、一次真实 update。所有只读进程重载同一个已保存结果，实际 update=0、callback 只有初次创建一次。每点 first/repeat 完全一致，保存结果像素逐字节匹配 writer；RGB 独立 CPU 最大误差 1 码值，alpha=0，未改阈值。

独立验证器重查真实 PID/内核对端登记、不同 server incarnation、read_only 策略、实际加载 DLL/运行库和源码/effect/全部证据哈希、原始请求/回执、前端 journal、注入文件与 pin 的实际关系、C01 原结果保持、原生确认状态与当前像素、零重放和正常卸载。已有集合 SHA256 全部未变。

本轮继续复用原生 DLL SHA256 d60a89071e963531fe2e79e5821aaec8c629fe708df783689110c2c375c45eff；仅报告 Adapter 和故障运行工具新增，不宣称原生实现发生改变。fault1 是 OBS30 首轮运行；fault2 固定机器复验卡哈希，作为最终双端证据，旧目录保留。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
# 使用上轮已构建的 c02-saved-command-gpu.dll
python -B tools/run_c02_completion_fault_probe.py --version 30 --run fault2
python -B tools/run_c02_completion_fault_probe.py --version 33 --run fault2
python -B tools/verify_c02_completion_fault_evidence.py --run fault2
python -B tools/verify_c02_saved_command_evidence.py --run save3
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

fault2 已保留；新运行换未用标签，核验使用相同标签。只读复核无需启动 OBS。若重新构建原生 DLL，其哈希可能改变，应重新生成对应双端证据。

输出原文：

```text
completion_fault_run: obs=30, cases=7, native_processes=10, actual_updates=1, reader_updates=0, negative_native_confirmations=0, restored_positive=True, normal_exits=10
completion_fault_run: obs=33, cases=7, native_processes=10, actual_updates=1, reader_updates=0, negative_native_confirmations=0, restored_positive=True, normal_exits=10
completion_fault_evidence: obs=30, cases=7/7, native_processes=10/10, actual_updates=1, reader_updates=0, pixel_captures=40/40, negative_native_confirmations=0, known_result_preserved=True, restored_positive=True, cpu_rgb_error=1, alpha_error=0
completion_fault_evidence: obs=33, cases=7/7, native_processes=10/10, actual_updates=1, reader_updates=0, pixel_captures=40/40, negative_native_confirmations=0, known_result_preserved=True, restored_positive=True, cpu_rgb_error=1, alpha_error=0
scope=current_native_C01_missing_or_mismatched_completion; actual_save_failure_publication_failure_powerloss_inflight_races_and_P4_completion=unverified
Ran 15 tests in 0.241s
OK
Ran 16 tests in 0.014s
OK
Ran 4 tests in 0.002s
OK
```

最终记录 review/runtime-private/c02-completion-fault-{30,33}-fault2/result.json。上一轮 save3 正常路径仍通过双端独立核验；保存服务 15 项、分发 16 项和身份 4 项回归通过。

## 下一张与保留边界

下一张仅验证当前入口的完成记录发布失败：实际原生写入已经发生、结果可知时，发布失败必须保留已知执行/结果，保存状态保持未确认，不能回退成“零变更”或允许自动重放。优先复用 C01 已有发布故障注入点，不新增平行写执行器。

本轮是“正常发布后文件被故障夹具移除/修改”及 host pin 不匹配，不是 OBS 原保存 API 失败、磁盘耗尽、发布中断、断电或恶意同用户篡改的实测。多历史命令持久回执、完整技师授权、CR12 在途变更、CR16 瞬时读取失败、真实输入变化、预览与 4K60 性能仍未关闭。实验仍是 17×9 RGBA8 不透明合成 SDR。

只运行并正常关闭私有测试 OBS；没有连接或操作客户 OBS，没有提交/推送或安装客户软件。C02/P4 未通过，18 项正式命令验收保持 planned。


## 2026-11-30 更新：发布故障整合验证

四个受信发布 hook 故障已在当前原生/C01链路通过双端验证：仅一次原生写入、发布器重试不重放，见 [本轮记录](81-c02-completion-publication-failure.md)。不是实际磁盘满/断电。下一张仅确认响应丢失的真实只读重连；C02/P4 未通过，正式验收仍 planned。最新快照 review/p4-closeout-worklist-c02-publication-failure-2026-11-30.csv。
