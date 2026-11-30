# C01 / CR07：历史已确认命令与较新观察分离

2026-11-30。CR07 的 GPU 隔离子集闭环已验证；正式命令验收、C01 整组与 P4 均未签收。

## 结论

OBS 30.0.0 / 33.0.3 各完成 10 场景（5 类 × RGBA8 sRGB / RGBA16F raw）、50 个独立辅助进程、20 次只读历史查询。历史 A 的结果保持 revision 1，当前 B 观察为 revision 2；查询 update 为 0，没有参数回滚，当前 GPU 像素始终等于 B 的输出。

B 的数值与 A 相同的场景也能区分新旧：两者像素相同，但 revision 与包含 revision 的状态摘要不同。历史证明损坏时 result=null，仍可独立返回已验证的当前观察；查询摘要不匹配时 result/observed 均为空。所有报告继续 blocked、may_replay=false，不批准画面、不把 B 自动确认成已保存命令。

相对独立 CPU 参考，8-bit RGB 最大误差 1 个码值，half 与 alpha 误差为 0，沿用既有阈值。新增 7 项语义检查、原保存关联服务 9 项回归及独立证据复核通过。

## 历史证据与当前证据的来源

历史 A：沿用上一轮原生 EXE，实际写入 gain=0.5 / revision=1，保存带原命令和语义摘要的滤镜 settings；独立进程回读后，由已有 GPUCommandSaveService 显式发布保存完成证明。之后显式生成只写一次的实验历史索引，外部保留其 pin。

历史索引关联原 ticket/pin、当时已核实的重启观察、当时的 reader PID/退出证据、像素路径、完成文件 SHA256 和原 result。查询时重新核对这些历史资源及完整完成证明。索引里的 archived_observation 只用于重建历史保存证据，绝不填进当前 observed。它是受信实验登记，不是新的生产归档/签名体系，也不承诺索引断电耐久性。

当前 B：新增 gpu_historical_query_probe 的 edit 模式，加载 A 的实际对象图，接纳新的 command-B（base revision=1）并实际调用一次 update。B 保存到另一个 owned root，不覆盖 A 的原图/完成证明。B 只保留自己的最新 lab_command，不靠它推断 A 的历史结果。

当前观察：另起两次新进程加载 B，分别验证当前 settings、revision、源/滤镜身份、输入上下文及 GPU 像素。只读服务分别调用旧证据验证和当前证据验证，报告两条轴：

- result：A 的原 revision/state_hash，只有历史完成证明仍有效才返回。
- observed：本次新进程 B 的实际 revision/state_hash/gain/reader PID；不可用时为空，不能拿 archived_observation、历史 gain 或默认值代替。

现有 GPU 保存服务的字段和证明函数保持不变。新历史服务只复用其只读验证能力，查询不调用 confirm、publish、obs_source_update 或任何修复路径。

## 预定义场景

tests/reference/gpu-historical-query-profile.v0.json 在运行前固定：

| 场景 | B 状态 | 查询 A 的预期 |
|---|---|---|
| newer_edit | gain=0.25，revision=2 | 保留 A 的已确认 result=revision 1；observed=revision 2 |
| same_gain_new_revision | gain=0.5，revision=2 | 像素虽与 A 相同，仍分开返回 revision/hash |
| invalid_history_completion | gain=0.25，revision=2；历史完成文件私有副本损坏 | 历史 unknown/result=null，当前 observed=revision 2 |
| invalid_history_index | gain=0.25，revision=2；历史索引私有副本不匹配 pin | 历史 unknown/result=null，当前 observed=revision 2 |
| wrong_query_hash | gain=0.25，revision=2；query 摘要错误 | unknown，result/observed 都为空 |

正常情况下编辑 B 前后，A 的原图、ticket、完成证明、索引和像素文件哈希完全一致。损坏负例在各自独立私有场景内显式修改活动历史文件，并将修改前原文保存在 before-fault 文件；查询不能扫描备用文件、恢复损坏记录或补造证明。

每个场景共五个辅助进程：写 A、回读并确认 A、加载 A 后写 B、回读 B 并查询 A、再次回读 B 并查询 A。两个查询进程均零 update、初始化 callback 仅一次；查询前后保护文件清单/摘要逐字节一致。B 的完成文件始终不存在，历史 A 的成功不会误批准 B。

7 项单元检查还验证：历史与当前分别返回、坏历史不抹掉合法当前观察、当前不可用或验证失败时不借旧缓存、错误摘要/身份不泄露两条状态、修改返回对象不改写原历史结果。当前暂不可用的单元模拟不等同于 CR16 真实运行中短暂读取失败已验收。

## 可复核命令与输出原文

新仓库根目录 PowerShell；重跑 GPU 换新 run 名：

```powershell
.\tools\build_gpu_identity_probe.ps1 -HistoricalQuery
python -B tools/run_gpu_historical_query_probe.py --version 30 --run history1
python -B tools/run_gpu_historical_query_probe.py --version 33 --run history1
python -B tools/verify_gpu_historical_query_evidence.py --run history1
python -B -m unittest discover -s tools -p test_gpu_historical_query_service.py
python -B -m unittest discover -s tools -p test_gpu_command_save_service.py
```

输出摘要原文：

```text
gpu_history_summary: obs=30, cases=10, workers=50, readonly_queries=20, query_updates=0, rollback=0, obs64_launched=0
gpu_history_summary: obs=33, cases=10, workers=50, readonly_queries=20, query_updates=0, rollback=0, obs64_launched=0
gpu_history_evidence: obs=30, cases=10/10, workers=50, readonly_queries=20, historical_revision=1, current_revision=2, query_updates=0, rollback=0, cpu_rgb_error=1, alpha_error=0, historical_result_and_current_separate=True
gpu_history_evidence: obs=33, cases=10/10, workers=50, readonly_queries=20, historical_revision=1, current_revision=2, query_updates=0, rollback=0, cpu_rgb_error=1, alpha_error=0, historical_result_and_current_separate=True
scope=CR07_single_historical_confirmation_plus_one_newer_edit; production_wire_identity_concurrency_and_retention=unverified
.......
----------------------------------------------------------------------
Ran 7 tests in 0.002s

OK
.........
----------------------------------------------------------------------
Ran 9 tests in 0.048s

OK
```

新增 EXE SHA256：66df136024b6e502900a001cb3778af78be1839321a180fad6975ed3481452a4。保留原 EXE 9a560fcdbd28a4f84fb9d7becbc605ba05e12bafc8d8734e01b5718e4dec54c5，未重建。review/runtime-private/gpu-history-{30,33}-history1/result.json 固定两份 EXE、effect、profile、相关源码哈希；context 固定输入、effect、运行库信息。每行保留 A/B 请求、五个进程的实际记录/退出码、原完成证明、历史索引/pin、保护文件前后摘要和所有原始 buffer。

独立验证器不调用历史服务或保存服务的 proof/inspect：重新核对 A/B 两条请求、历史完成文件和资源哈希、独立状态摘要、当前 raw buffer 与 CPU 算式、旧资源不变性、损坏负例、查询屏蔽与零写入。源码和运行库哈希也复核。

## 收口状态与边界

CR07 现有状态从“只有 accepted 历史子集”增加为“单条历史已确认命令 + 一次较新 GPU 编辑”的隔离证据；仍非统一正式 wire 的签收。当前快照见 [工作组](../review/p4-closeout-worklist-cr07-2026-11-30.csv)与[命令矩阵](../review/p4-closeout-command-evidence-cr07-2026-11-30.csv)，旧 CSV 保留。所有正式 status 仍 planned，C01 仍 partial_evidence。

下一张卡限定 CR06：本 GPU 关联路径的完成记录发布失败，必须保留已知执行事实并保持未知、禁止重放；随后再归并 CR11 的保存完成后响应丢失。本轮不进入 C02、不增加调色工具。

本轮只有一条历史命令和一次较新编辑、同机同版本正常退出、新进程读回。历史索引/pin 来自受信实验启动器，身份仍沿用 C01 的实验上下文/实例代理；没有生产授权、归档保留策略、并发/在途目标变化或断电证明。

独立读回进程正常结束后，Python 检查只访问受保护证据文件；没有与正在运行的客户 OBS 通信。零回滚结论限于本实验参数文件、原生 update 计数与后续新进程像素验证，不代替 P5 界面显示或 C02 真实持续写通道验收。

GPU 仍是实验增益路径，未实现正式色彩科学、真实相机输入、独立预览或 4K60。未提交、推送、安装，未操作客户 OBS；P4 继续未通过。

## 2026-11-30 更新：CR06 GPU 完成发布失败子集

两端各14场景/42进程通过；12个故障尝试未知但保留已知执行和result，后续10个仍未知、2个已发布后清理失败可只读确认。零参数重放/读取更新、像素不变，新增9项边界检查与旧9项回归通过。详见 [CR06记录](69-p4-gpu-completion-publication-failure.md)，当前CSV另存cr06快照。C01仍partial_evidence、18项仍planned；下一张只做CR11正常保存完成后确认响应丢失，之后复核C01收口，不自动新增故障或进入C02。
