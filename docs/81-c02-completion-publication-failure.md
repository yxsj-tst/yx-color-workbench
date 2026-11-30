# 当前原生链路：完成记录发布失败边界

2026-11-30。状态：四个受信发布故障注入点在 OBS 30.0.0 / 33.0.3 通过。不是实际磁盘耗尽、断电、OBS 原保存失败或管道响应丢失的实测；C02/P4 未整体通过。

## 实现与作用域

新增 NativeCommandPublicationAttemptService，继承当前正常证明与故障报告 Adapter，复用 C01 的 publish_completion_record 及其已有故障 hook。不修改原生 submit、DLL、渲染、原正常服务或既有发布器。

权限与命令/执行证据先核对，_proof 在发布 try/catch 外执行：错误查询摘要或不成立的执行证明不会被重新包装成“已知执行”。只有发布阶段的 OSError/ProtocolError 才进入失败边界，返回 status=unknown、execution=saved_command_observed、原 result、scope=none、blocked、may_replay=false 与明确 publication_error。

故障 hook 是可信测试协调方直接传入的 callable，不是客户端 JSON 的字段。此次是在原生 writer 已实际执行、正常保存且 fresh reader 已零更新读回后，验证 C01 完成记录发布失败。它不会再次调用原生 writer 或修改滤镜参数。

## 四个注入点

[复验卡](../review/c02-publication-failure-acceptance-v0-lab.csv)固定以下阶段，每个阶段使用独立 attempt 目录；原始 writer/reader 的已 pin 证据按字节复制至目录，身份、命令、结果、状态摘要和输入不变。

| 阶段 | 注入错误 | 故障后实际文件 | 后续只读判断 |
|---|---|---|---|
| before_open | OSError(ENOSPC=28) | 没有临时文件、没有最终文件 | 未确认，保留已知结果 |
| prefix_written | OSError(ENOSPC=28) | 已关闭的前半段临时文件，没有最终文件 | 临时文件不算完成，未确认 |
| record_closed | OSError(EIO=5) | 完整且已关闭的临时文件，没有最终文件 | 没有最终发布仍未确认 |
| published | OSError(EIO=5) | 完整最终文件已发布，清理临时链接前报错 | 可重新核验并确认 |

四次发布调用异常返回都保留已知执行/原结果，不能当成“零变更”或允许命令重放。published 阶段尤其不能推断“抛错＝文件不存在”：此时完整记录确已通过 NTFS hard link 发布，后续 inspect 与原生只读查询都可以确认，不是误报成功。

每个阶段之后重试的只有完成记录发布器。前三个阶段补成完整最终记录；published 阶段幂等接受已存在的同一证明，不改写它。再次启动只读进程查询及重试原命令都返回已确认，新的写命令仍 blocked_readonly。原有临时文件和原始片段作为证据保留，不用清理它们掩盖失败形态。

## 双端结果与独立核验

每端一个原生 writer、两个正常路径 reader、每故障两个 reader，共 11 个独立原生进程。总 update=1；其余十个读进程 update=0，没有原生命令重放。baseline 与各次查询共 44 点 GPU 读回，first/repeat 相同，结果像素与 writer 保存前逐字节一致；CPU 最大 RGB 误差 1 码值、alpha=0，未改判据。

独立核验器检查真实 PID/内核对端、read_only 策略、原始请求/回执、输入和 effect、前端 journal、所有证明与源码/运行库哈希、实际 fault hook 顺序、临时文件的精确长度/字节、最终文件是否存在及发布后 NTFS 同文件关系。还检查失败报告没有清空原结果、原生临时文件不提前确认、每次只读重试零 update/额外 callback、发布器重试后成功确认以及正常卸载。已有集合 SHA256 未变。

此次使用的原生 DLL 仍为 d60a89071e963531fe2e79e5821aaec8c629fe708df783689110c2c375c45eff，没有新建平行写执行器。证据目录 review/runtime-private/c02-publication-failure-{30,33}-pub1/result.json，包含各 attempt 原始/临时文件、发布失败与重试报告、原生查询的前后完整证据。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
# 复用已构建的 c02-saved-command-gpu.dll
python -B tools/run_c02_publication_failure_probe.py --version 30 --run pub1
python -B tools/run_c02_publication_failure_probe.py --version 33 --run pub1
python -B tools/verify_c02_publication_failure_evidence.py --run pub1
python -B tools/verify_c02_completion_fault_evidence.py --run fault2
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

pub1 已保留，新运行换未用标签，verify 使用对应标签。只读复核无需启动 OBS。若重新构建原生 DLL，应产生对应哈希的新双端证据。

输出原文：

```text
publication_failure_run: obs=30, publication_faults=4, native_processes=11, actual_updates=1, reader_updates=0, known_result_preserved=True, publication_retry_only=True, normal_exits=11
publication_failure_run: obs=33, publication_faults=4, native_processes=11, actual_updates=1, reader_updates=0, known_result_preserved=True, publication_retry_only=True, normal_exits=11
publication_failure_evidence: obs=30, fault_stages=4/4, native_processes=11/11, actual_updates=1, reader_updates=0, pixel_captures=44/44, known_result_preserved=True, partial_file_not_confirmed=True, published_file_reconciled=True, publication_retry_updates=0, cpu_rgb_error=1, alpha_error=0
publication_failure_evidence: obs=33, fault_stages=4/4, native_processes=11/11, actual_updates=1, reader_updates=0, pixel_captures=44/44, known_result_preserved=True, partial_file_not_confirmed=True, published_file_reconciled=True, publication_retry_updates=0, cpu_rgb_error=1, alpha_error=0
scope=trusted_publication_OSError_hooks_after_known_native_execution; actual_disk_full_powerloss_OBS_save_failure_wire_response_loss_and_P4_completion=unverified
Ran 15 tests in 0.239s
OK
Ran 16 tests in 0.012s
OK
Ran 4 tests in 0.002s
OK
```

上一轮 fault2 的双端七场景/40 点像素独立复核仍通过；保存、分发、身份回归共 15/16/4 项通过。

## 下一张与保留缺口

下一张只验证保存确认响应丢失后的只读重连对账：证明已经发布但客户端没拿到响应时，不重放命令；新核实会话查询同一身份/命令/摘要，查回既有结果，门禁不自动打开。此次 published hook 抛错不是实际管道响应丢失，不能替代该验证。

本轮的 ENOSPC/EIO 是现有受信 hook 抛出的异常，不是把磁盘真正填满或拔电。实际 OBS 保存失败、非正常退出、多历史命令持久回执、完整授权、CR12 在途失效、CR16 临时观察失败、真实输入变化、预览/4K60 性能仍待。仍为 17×9 RGBA8 不透明合成 SDR。

仅运行并正常关闭私有测试 OBS；没有连接或操作客户 OBS，没有提交/推送或安装客户软件。C02/P4 未整体通过，18 项正式命令验收仍 planned。


## 2026-11-30 更新：有限收口审查

当前执行导航更新为 [P4 六包有限收口](82-p4-finite-closeout-review.md)。保留原五组、18条正式验收及冻结契约；本轮仅静态审查，未签收或启动新实验。下一张只做当前管道确认响应丢失后的只读重连；完成安全收口后必须继续最小预览和性能证据，P4通过后仍需P5/P6/P7。旧结论保留为历史，不据文档更新自动过Gate。
