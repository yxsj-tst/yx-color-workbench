# C01 第一段：GPU 命令与保存完成证据关联

2026-11-30。完成 docs/66 所列第一张执行卡；C01 整组和 P4 仍未通过。

## 本轮结论

OBS 30.0.0 / 33.0.3 每端各 12 场景（RGBA8 sRGB / RGBA16F raw × 6 类场景），各 36 个独立原生进程。正常路径在新进程回读后确认与具体命令关联的保存证据；再次启动独立进程查询时，参数 update 为 0、GPU 像素与保存前逐字节一致。

每端 2 个正常格式路径确认、10 个负例保持 unknown。命令记录缺失、请求摘要/命令 ID/结果 revision 不匹配、完成记录缺失时，即使 gain、revision 和像素均相同，也不能确认该命令保存完成。查询不补记录、不重放、不解除 blocked。

相对独立 CPU 算式，8-bit RGB 最大误差 1 个码值，half 与 alpha 误差 0。新增服务 9 项检查和原恢复服务 15 项回归通过；独立离线核验通过。所有状态仅为实验 process_restart_readback 范围，不是正式生产 committed 或画面批准。

## 字段来源与核对规则

| 字段/证据 | 来源 | 核对 |
|---|---|---|
| installation / context | 受信隔离启动器固定标识 | ticket、原命令、原生观察一致；不冒充真实前端集合身份 |
| source UUID / filter 实验实例代理 | 实际源/滤镜对象 getter | 原命令、保存图、新进程 getter 一致；正式实例身份待 C02 |
| command_id / 原始请求 | 受信网关严格整数请求 | 原生写入 lab_command，保存图与重载后的实际 settings 必须完整匹配 |
| request_hash | request codec 的 semantic_hash | 服务端重新计算，覆盖绑定、动作、base revision、payload、输入/兼容声明 |
| base/result revision | 原命令 base=0；实际 update 结果=1 | 保存的命令记录、参数 revision、新进程 callback 状态一致 |
| input_semantics_hash | 规范化实验 render context 的 SHA256 | 绑定输入字节、尺寸/格式、图形标记、effect 与 obs.dll 哈希和实验映射 |
| result state_hash | 独立 gpu-lab-command-state-v0 域 | 对 revision、gain、render context 重新计算；不拿旧 no-render 整数 state_hash 当 GPU 状态摘要 |
| GPU 证据 | 实际 filter render 的 first/repeat buffer | 原进程与两次新进程读回逐字节一致，另与 CPU 算式比较 |
| 保存完成记录 | 显式确认服务发布 | 关联完整身份、命令/摘要、result、输入摘要、保存图/输入/像素哈希，独立查询只读取 |

仍使用 scratch-product-v0/no-render-v0 整数请求来表达实验意图，a=50、b=0 仅经私有映射得到 lab_gain=0.5；GPU render context/state hash 使用新的实验域。它不是正式调色参数协议，也没有修改冻结契约或旧 schema。

## 路径与复用

新增 gpu_command_save_probe.cpp：先注册私有源/滤镜并报告实际 UUID，再接受唯一一条严格网关请求。有效更新将 gain、revision、lab_command 元数据一起传入 obs_source_update，等待真实 tick/callback/GPU 读回完成后，使用 obs_save_source 保存实际对象图。lab_command 含原请求、请求摘要和结果 revision；不是控制侧看到相同参数后补造一个命令记录。

每个场景固定三个原生进程：

1. save：初始 gain=1，实际提交 gain=0.5，保存真实命令元数据与源图，正常退出。
2. read1：新进程用 obs_load_private_source 加载，零参数更新。确认服务先只读观察，因完成文件尚不存在而报告 unknown，但保留 saved_command_observed。受信显式 confirm 在核对新进程回读后发布完成记录。
3. read2：再次新进程加载，独立只读核对。正常路径才能报告 save_confirmed_process_restart；负例保留 unknown，且像素仍可完全相同。

保存确认范围需要重启回读证据，因此显式完成确认发生在 read1 后，而不是在 save 结束前提前承诺。read2 验证确认发布后另一次新进程仍可查回。

原 RestoreRecoveryService 只接受 restore_scratch 资源链，不能直接套用 GPU 源图。此次将其已有完整写入/flush/fsync/自校验/NTFS 排他 hard-link 发布逻辑抽成同模块的 publish_completion_record，原 confirm 与新增 GPU 适配器共用；旧资源恢复 proof/响应语义保持。15 项旧服务测试通过，但没有重跑全部旧 OBS 前端故障矩阵。

新 gpu_command_save_service 只负责这份实验 GPU 图的关联检查，复用 safe_path、严格 JSON、规范化字节及上述发布器。查询不调用发布函数。ticket 路径和 pin 来自受信启动器，不接受客户端自授予文件权限；新进程 PID/正常退出证据也由测试启动器提供，不来自未核实 JSON 声明。

## 固定场景

测试清单 tests/reference/gpu-command-save-profile.v0.json 在运行前固定，像素阈值沿用既有实验：

| 场景 | read2 前的安排 | 预期 |
|---|---|---|
| success | 完整命令与完成记录保留 | save_confirmed_process_restart |
| missing_command | 仅删除保存图中的 lab_command，参数不变 | unknown |
| wrong_request_hash | 改保存命令记录的摘要，参数不变 | unknown |
| wrong_command_id | 改保存命令 ID，参数不变 | unknown |
| wrong_result_revision | 改命令记录结果 revision，实际参数 revision 不变 | unknown |
| missing_completion | 不执行显式发布，查询不得自动创建 | unknown，保留已知 saved_command_observed |

前四个修改负例在 read1 完整证据已确认后，修改当前私有测试图；原图另存 original-saved.json，原完成文件不覆盖。read2 既要检测命令/保存证据不符，也不能为了匹配完成记录而改回参数或重写文件。所有负例的 GPU 像素仍为同一 gain=0.5，专门验证“像素相同不能补足命令证据”。

## 可复核命令与输出原文

仓库根目录 PowerShell；重新运行 GPU 请换新 run 名：

```powershell
.\tools\build_gpu_identity_probe.ps1 -CommandSave
python -B tools/run_gpu_command_save_probe.py --version 30 --run commandSave1
python -B tools/run_gpu_command_save_probe.py --version 33 --run commandSave1
python -B tools/verify_gpu_command_save_evidence.py --run commandSave1
python -B -m unittest discover -s tools -p test_gpu_command_save_service.py
python -B -m unittest discover -s tools -p test_restore_recovery_service.py
```

输出摘要原文：

```text
gpu_command_save_summary: obs=30, cases=12, workers=36, reader_updates=0, replay=0, obs64_launched=0
gpu_command_save_summary: obs=33, cases=12, workers=36, reader_updates=0, replay=0, obs64_launched=0
gpu_command_save_evidence: obs=30, cases=12/12, workers=36, confirmed=2, unknown=10, reader_updates=0, restart_pixel_difference=0, cpu_rgb_error=1, alpha_error=0, replay=0, write_gate=blocked
gpu_command_save_evidence: obs=33, cases=12/12, workers=36, confirmed=2, unknown=10, reader_updates=0, restart_pixel_difference=0, cpu_rgb_error=1, alpha_error=0, replay=0, write_gate=blocked
scope=C01_first_slice_command_save_restart_association; historical_committed_inflight_changes_power_loss_and_product_gate=unverified
.........
----------------------------------------------------------------------
Ran 9 tests in 0.045s

OK
...............
----------------------------------------------------------------------
Ran 15 tests in 0.257s

OK
```

新增 EXE SHA256：9a560fcdbd28a4f84fb9d7becbc605ba05e12bafc8d8734e01b5718e4dec54c5。私有证据 review/runtime-private/gpu-command-save-{30,33}-commandSave1/result.json 固定 EXE/effect/profile/源码哈希；render context 固定输入、两份 effect 与运行库哈希。保留原请求、native lab_command、ticket/pin、完成记录、保存图及修改前原图、三个原生阶段的记录/日志/退出码和 first/repeat buffer。

独立验证器不调用新服务的 proof/confirm/inspect，而是重新计算请求摘要、独立 GPU 状态摘要、保存图/像素哈希和 CPU 像素差，检查正常完成记录的完整内容及每种负例确实修改了指定字段。服务 9 项检查还核对查询不写文件、无授权不能发布、同进程不算重启、pin 变化失败关闭、缺完成文件不补写、冲突完成文件不覆盖。

## C01 归属与剩余

本轮给 CR02/CR05 增加 GPU 命令跨进程关联的子集证据，正式状态仍 planned；C01 仍 partial_evidence，没有整组签收。新的当前状态表为 [C01 第一段后工作组](../review/p4-closeout-worklist-c01-first-slice-2026-11-30.csv)和[命令证据矩阵](../review/p4-closeout-command-evidence-c01-first-slice-2026-11-30.csv)，旧表保留。

下一张卡限于 C01 的 CR07：历史已确认命令遇到较新编辑时，区分原命令 result 与当前 observed，不能把当前画面回写成历史状态。CR06 的本 GPU 路径完成发布失败、CR11 的保存完成后确认丢失仍待各自归并，不将本轮缺文件负例当作它们已通过。

本轮只验证正常退出、同版本、同机新进程，未验证断电、并发、在途对象变化、完整生产身份/权限、真实相机/HLG/Log、独立预览或 4K60。pin/路径/进程来源仍为受信实验启动器；源/滤镜 UUID 来自实际对象，installation/context 和正式实例身份代理问题仍属于 C02。保存图为自有单源实验，不是客户完整 OBS 场景集合。

P4 与正式验收状态不变。未提交、推送、安装，未操作客户 OBS；本轮构建并实际执行隔离 EXE，没有部署到客户插件目录。

## 2026-11-30 更新：CR07 GPU 历史结果分离子集

已补历史 A 保存确认后应用 B，再只读查询 A 的闭环，两端各 10 场景/50 进程/20 次查询通过。result 保持 revision 1，当前 observed 为 revision 2；同值新revision也可区分，坏历史保持未知，错误查询摘要不返回新旧状态；零 update/回滚。详见 [CR07 记录](68-p4-historical-result-current-observation.md)。当前 CSV 另存 cr07 快照，旧表保留，C01 仍 partial_evidence、18 项仍 planned。下一张卡仅做 CR06 完成记录发布失败，随后 CR11；不进入 C02 或新增工具。
