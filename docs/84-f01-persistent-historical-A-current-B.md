# F01 CR07：持久确认 A 与较新 B 当前观察分离

2026-11-30。状态：当前原生入口中“一条已确认 A→一次较新 B 编辑→历史查询/重试与重启读取”双端子集通过，CR07 可进入统一复核；正式状态仍 planned，F01/P4 未签收。

## 修正的问题

上一版 journal 保存只输出本进程 receipts，新 writer 会丢掉已有 A 条目；查询旧候选还要求当前 revision/value 等于旧结果，所以 B 改变画面后无法查回历史 A。新增独立历史原型组件，保留旧组件与运行证据：

- c02_historical_command_journal.inc 在保存新 B 时合并实际加载的旧条目，A 内容不改写，每条记录保存自身 writer PID/incarnation。journal 顶层最新 writer 可以是 B，不能据此把 A 的来源也改成 B。
- 历史 A 的确认核对 A 自己的固定 C01 证明、完整目标身份、command/hash/input、结果 revision/value/状态摘要和原 writer，而不是要求当前画面退回 A。
- response 中 receipt.result_* 仍指 A；observed_revision/value 与本次 GPU capture 指 B，分别记录，不互相覆盖。
- 没有 A 的可信 proof pin 且当前已经是 B 时，返回 historical_unconfirmed、不返回已确认 A 回执，不从旧 journal 自述补造执行证据。

writer 更新仍通过既有唯一 submit/GPU 入口，没有另建写执行器，也不会为了查询历史回执重新应用参数。

## 格式、来源和 GPU 证据范围

新增来源字段使用 native-command-journal-v1-lab；不把旧 v0 实验数据悄悄标成新格式。NativeHistoricalCommandSaveService 只增加 v1/provenance 检查，继续复用正常 C01 proof 与独占发布器；四份冻结 P3 契约不变。

实现对不兼容/损坏 journal 保留原对象并阻止新写入，不做自动迁移；该保护逻辑本轮静态核对，旧格式迁移/坏格式故障尚未单独运行验收，不能称为已验证迁移能力。

新增 gpu_verification_scope：历史已确认 A 使用 pinned_original_result，引用 A 的既有证明；较新 B 的当前帧由 capture_ok 与 GPU 原始字节独立核验。未确认重载候选使用 current_loaded_state，当前原生新执行为 native_execution。不能拿 B 的当前像素核验来冒充 A 的原执行像素。

## 六进程与固定场景

[复验卡](../review/c02-historical-command-acceptance-v0-lab.csv)固定七个检查目标。每端：

| 进程 | 实际行为与状态 | update |
|---|---|---:|
| writer | A gain=0.5，result revision=1；正常保存 | 1 |
| reader_unconfirmed | 新进程只读读回 A，尚无完成证明 | 0 |
| reader_confirmed | C01 发布 A 证明后只读确认 A | 0 |
| writer_B | 用另一条明确授权执行 B，gain=0.25/current revision=2；同进程查询/重试 A，画面不回退 | 1 |
| reader_after_B | 重启后查询 A：result=1/value=11，observed=2/value=33；原命令重试仍不回退 | 0 |
| reader_without_A_pin | 当前 B 不变；没有 A pin 时 A 为 historical_unconfirmed，不猜成功 | 0 |

只提供 A 的证明：查询 B 时 persistence 仍 unconfirmed，不能因为 A 已确认就把 B 也确认。错误 A 摘要产生 command_conflict，新的写命令在只读 reader 中 blocked_readonly。

A 与 B 都有独立 command_id/语义摘要/结果状态摘要及来源。A 条目在 B 保存和后续只读保存中逐字段保持不变；A 的完成证明 SHA256 和其原 writer/reader 快照哈希也保持不变。新 B 条目保存，但没有 B 自己的完成记录，所以即使 B 参数已在重启时可见，也不升级为保存确认。

## 独立核验结果

OBS30.0.0 /33.0.3 每端六个进程、29点读回，总 update=2，恰好 A/B 各一次。其他进程 update=0；B 之后所有读回/历史查询/旧命令重试都保持 B 像素，first/repeat一致。原 A 像素与 B 确实不同。独立 CPU 参考最大RGB误差1码值，alpha=0；未改阈值。

离线核验器重查原始帧/请求摘要、两个结果状态摘要、C01不可变证明、逐条writer来源、v1 journal合并、当前原生observed与receipt分离、GPU验证scope、实际参数/callback计数、内核对端与权限、真实DLL路径、运行库/源码/effect/全部证据哈希。已有集合SHA256未变，六进程均正常卸载。

最终 DLL SHA256：c804feb3c1c920b181ff49ef989bff768162fcda031c14c0fba94cf7bc4b5c47。最终 evidence：review/runtime-private/c02-historical-command-gpu-{30,33}-hist4/result.json。hist1–hist3 是本轮中间迭代，保留原始目录；最终结论依据 hist4，不把早期记录改写为最终版本。

## 可粘贴命令与输出原文

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_historical_command_gpu_probe.ps1
python -B tools/run_c02_historical_command_gpu_probe.py --version 30 --run hist4
python -B tools/run_c02_historical_command_gpu_probe.py --version 33 --run hist4
python -B tools/verify_c02_historical_command_evidence.py --run hist4
python -B tools/verify_c02_confirmation_loss_evidence.py --run loss1
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
python -B tools/test_windows_pipe_identity.py
```

hist4 已存在；新运行用未使用标签，verify使用相同新标签。只读复核不启动OBS；重建DLL后需生成对应哈希的新双端运行证据。

```text
history_run: obs=30, native_processes=6, actual_updates=2, readonly_updates=0, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, normal_exits=6
history_run: obs=33, native_processes=6, actual_updates=2, readonly_updates=0, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, normal_exits=6
history_evidence: obs=30, native_processes=6/6, actual_updates=2, readonly_updates=0, pixel_captures=29/29, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, cpu_rgb_error=1, alpha_error=0
history_evidence: obs=33, native_processes=6/6, actual_updates=2, readonly_updates=0, pixel_captures=29/29, historical_result_revision=1, current_revision=2, A_proof_unchanged=True, A_retry_rollbacks=0, B_not_confirmed_by_A=True, missing_A_pin_unknown=True, cpu_rgb_error=1, alpha_error=0
scope=one_persistent_confirmed_A_after_one_newer_B_current_native_path; general_history_migration_full_response_validation_runtime_races_and_P4_completion=unverified
Ran 15 tests in 0.243s
OK
Ran 16 tests in 0.011s
OK
Ran 4 tests in 0.002s
OK
```

上一轮 loss1 的双端只读重连证据仍通过。保存/分发/身份15/16/4项回归通过。

## 有限清单状态与下一步

CR07转为 ready_for_consolidated_review，不改正式planned。18条现为11条可统一复核、6条执行缺口、1条策略检查；F01原有CR07/CR11两处执行缺口都有当前入口证据。

下一张只做 F01 现有证据归并与 CR17 策略核对：确认“保存成功不等于画面已批准或客户已交付”，统一结果映射及作用域。它不是再增加运行时故障或实现审批界面。F01复核后按既定顺序进入F02，请求/响应失败关闭与查询边界仍未据本轮通过。

本轮是单个固定目标、一条历史A、一次较新B；不代表完整历史版本管理、任意多命令持久目录、旧格式迁移、全部生产授权、真实输入变化或CR12/CR16竞态已完成。仍是17×9 RGBA8不透明合成SDR，不代表预览/4K60或真实设备验收。

未提交/推送、未安装客户软件、未连接或操作客户OBS；只构建并部署私有实验DLL、正常运行/关闭私有宿主。P4未签收，P7未批准产品实现。


## 2026-11-30 更新：F01范围内静态复核完成

F01十条证据与CR17策略已归并，见 [本轮审查](85-f01-evidence-and-approval-boundary-review.md)。本轮无新运行实验，F01待F02结果消费适配和F06固定版本签收，不改正式planned。最新六包/audit快照为 after-f01，分类12/6/0；下一张只做F02-01版本化响应封套与真实客户端失败关闭。
