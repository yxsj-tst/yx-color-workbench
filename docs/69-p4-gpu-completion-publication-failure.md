# C01 / CR06：GPU 完成记录发布失败边界

2026-11-30。CR06 的 GPU 隔离路径子集已验证；正式验收、C01 整组和 P4 均未签收。

## 本轮结果

OBS 30.0.0 / 33.0.3 各通过 14 场景（7 类 × RGBA8 sRGB / RGBA16F raw）、42 个独立辅助进程。每端 12 个故障发布尝试均返回 unknown，同时保留 saved_command_observed 和已知 result revision/state_hash；不会将发布失败改称参数执行失败，也没有回滚、自动重发或丢掉已知执行事实。

每端后续只读查询有 10 场景继续 unknown；2 个“已发布后清理失败”场景查到完整有效记录，能确认 process_restart_readback。2 个正常对照始终可确认。读取零参数更新，查询像素与已执行结果逐字节一致；RGBA8 相对 CPU 参考最大 RGB 误差 1，half 和 alpha 为 0。

新增 9 项边界检查、原保存关联服务 9 项回归和独立证据复核通过。所有返回保持 write_gate=blocked、may_replay=false；失败返回 persistence_scope=none，只有后续读到有效完整证明才可明确进程重启回读作用域。

## 实现边界

新增 GPUCompletionAttemptService 继承已有 GPUCommandSaveService，复用 ticket/原命令/真实源图/新进程/像素的验证函数，以及已有 publish_completion_record。没有复制或修改底层发布器，没有另写保存格式，也没有修改旧正常服务和历史查询服务。

确认权限、请求关联和执行证明验证在发布异常捕获之前完成。仅当这些验证已通过，才进入发布器；因此不能把无效执行证据或未授权请求伪装为“已知执行、保存未知”。发布阶段发生 OSError 或冲突记录校验失败时，返回 unknown，保留刚刚验证的 result 和执行观察。代码不会再次调用发布器，也不会调用参数 update。

fault 是受信测试进程传入的 Python callable，不来自请求 JSON。它只在共享发布器已有阶段注入异常；查询完全不调用此钩子或发布器。

保留旧 GPUCommandSaveService 的既有行为与历史证据；新适配器专门承担 CR06 的发布失败报告边界，正常成功仍返回相同保存观察。正式协议和产品全局写入口尚未因此替换。

## 预定义场景及实际文件

清单 tests/reference/gpu-completion-failure-profile.v0.json 在运行前固定：

| 场景 | 故障位置/事实 | 发布尝试返回 | 新进程只读查询 |
|---|---|---|---|
| healthy | 无故障对照 | 确认 | 确认 |
| fail_before_open | before_open 注入 OSError | unknown，保留 result | unknown；没有正式记录 |
| fail_prefix | prefix_written 注入 ENOSPC | unknown，保留 result | unknown；保留半写 tmp，不认领 |
| fail_closed | record_closed 注入 OSError | unknown，保留 result | unknown；完整 tmp 仍未发布，不认领 |
| occupied_directory | completion.json 被测试目录占用，真实文件读取失败 | unknown，保留 result | unknown；目录不删除/替换 |
| conflicting_record | 已有不同内容的 completion.json，发布器拒绝覆盖 | unknown，保留 result | unknown；原字节保持 |
| fail_after_publish | 正式记录已 hard-link 发布，published 钩子抛错，尚未清理 tmp | unknown，保留 result | 发现完整匹配记录后确认；不重写、不清理 tmp |

三个前置注入和已发布后注入均为受控模拟，不代表实际耗尽磁盘、破坏 NTFS 或真实系统故障已测。目录占用与冲突文件是实际私有文件系统行为。半写 tmp 的内容必须恰为规范证明字节前半段；closed/published tmp 必须是完整证明。独立复核逐项验证这些实际文件，而不是只相信阶段标签。

“发布失败”不必然等于“记录未发布”。fail_after_publish 首次返回仍保守 unknown；后续查询只按已存在的完整证明核实，不因上一次失败记录而否认确实存在的完成证据，也不调用 confirm 补写。

## 同一 GPU 路径与只读证据

每个场景沿用上一张卡的三个原生进程：

1. save：实际更新 gain=0.5/revision=1，将原命令/语义摘要随滤镜 settings 保存后正常退出。
2. read1：新进程只读加载并读回 GPU，零 update；控制侧先核实执行/保存图证据，再进行唯一一次显式完成发布尝试并注入故障。
3. read2：再次新进程只读加载，同一 GPU 结果与参数不变，再查询完成证据；重复查询前后原图、ticket、输入、正式完成记录和全部遗留 tmp 的摘要/类型完全一致。

已知执行事实来自严格关联的原生命令记录、保存图和独立重启读回，不能仅凭参数数值相同。发布失败前后原始参数图、原命令、输入与 save buffer 字节不变。原生执行器只更新一次，后续读取 update 为 0，callback 只初始化一次。

本卡的发布错误发生在原始 OBS 源图已经正常保存、新进程已经回读之后，针对的是控制侧“完成记录”发布。它不证明 OBS 原始场景保存失败时的行为，也不是对正在直播的客户 OBS 做磁盘故障操作。无独立预览、节目输出或实际相机链路验收。

## 可复核命令与输出原文

仓库根目录 PowerShell；重跑 GPU 使用新 run 名：

```powershell
python -B tools/run_gpu_completion_failure_probe.py --version 30 --run completionFailure1
python -B tools/run_gpu_completion_failure_probe.py --version 33 --run completionFailure1
python -B tools/verify_gpu_completion_failure_evidence.py --run completionFailure1
python -B -m unittest discover -s tools -p test_gpu_completion_attempt_service.py
python -B -m unittest discover -s tools -p test_gpu_command_save_service.py
```

输出摘要原文：

```text
gpu_completion_failure_summary: obs=30, cases=14, workers=42, reader_updates=0, replay=0, obs64_launched=0
gpu_completion_failure_summary: obs=33, cases=14, workers=42, reader_updates=0, replay=0, obs64_launched=0
gpu_completion_failure_evidence: obs=30, cases=14/14, workers=42, failed_attempts_unknown=12, known_results_preserved=14, later_unknown=10, published_cleanup_verified=2, reader_updates=0, pixel_difference=0, cpu_rgb_error=1, alpha_error=0, replay=0, write_gate=blocked
gpu_completion_failure_evidence: obs=33, cases=14/14, workers=42, failed_attempts_unknown=12, known_results_preserved=14, later_unknown=10, published_cleanup_verified=2, reader_updates=0, pixel_difference=0, cpu_rgb_error=1, alpha_error=0, replay=0, write_gate=blocked
scope=CR06_GPU_completion_publication_boundary; real_disk_full_power_loss_original_OBS_save_and_production_wire=unverified
.........
----------------------------------------------------------------------
Ran 9 tests in 0.027s

OK
.........
----------------------------------------------------------------------
Ran 9 tests in 0.055s

OK
```

本轮只有新增 Python 适配器/驱动/验证与文档，无原生源或 effect 修改，未重建或部署 DLL。实际运行沿用已构建原生 EXE 9a560fcdbd28a4f84fb9d7becbc605ba05e12bafc8d8734e01b5718e4dec54c5。私有证据 review/runtime-private/gpu-completion-failure-{30,33}-completionFailure1/result.json 固定 EXE/effect/profile/相关源码哈希；context 记录输入、effect、运行库信息。

每行保留原生执行与回读记录、尝试/后续查询报告、阶段 trace、错误类型/errno、保护文件前后摘要、实际完成文件/半写或完整 tmp、所有 first/repeat buffer 与三进程日志/退出码。独立验证器不调用适配器的 confirm/inspect/proof，重新计算关联摘要、完成证明及 CPU 像素，核对每阶段文件的精确字节、目录占用、冲突文件保留和一次阶段轨迹。

9 项新检查还覆盖：已发布后错误需只读核实、半写 tmp 不补写、目录/冲突文件不替换、发布器只调用一次、无效 proof 不被重新标为已知执行、权限不足在 proof 前拒绝。

## 收口与下一张卡

本轮给 CR06 增加同一 GPU 保存关联路径的发布异常子集证据。当前快照见 [工作组](../review/p4-closeout-worklist-cr06-2026-11-30.csv)和[命令矩阵](../review/p4-closeout-command-evidence-cr06-2026-11-30.csv)，旧快照保留。C01 仍 partial_evidence，18 项正式状态仍 planned。

下一张卡只做 CR11：正常保存及完成记录发布已经成功，但向客户端交付确认时丢失，重连仅查询同一作用域的原命令，不自动重放。该卡之后先复核 C01 退出条件和证据归属，不默认追加新故障或进入 C02。

仍未覆盖实际磁盘写满、断电/驱动错误、并发/在途身份变化、完整生产权限和正式 wire；也不将“已发布后清理失败”冒充“正常确认响应丢失”的 CR11 已完成。本轮仍为受信本机实验、scratch 参数到 gain 的私有映射，不是正式调色功能或生产 committed。

未提交、推送、安装，未操作客户 OBS。P4 继续未通过。

## 2026-11-30 更新：CR11 与 C01 专项收口复核

CR11 两端各10场景、40原生/40控制进程、20次重连查询通过。8个丢失/半段确认先未知并保留执行事实，可用完整证据只读查回；缺正式完成记录继续未知，无补写/参数重放。见 [CR11记录](70-p4-gpu-completion-response-loss.md)。已复核C01八项归属，结论为 [可进入C02整合](71-p4-c01-exit-evidence-review.md)，停止继续扩展本专项；这不是C01正式签收或P4通过。新CSV为cr11-review快照，原18项仍planned。下一张只做C02最小写入口接缝/字段归属及一个整合切片的范围定义。
