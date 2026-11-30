# C02-S2a 安装锚点与实际滤镜绑定检查

2026-11-30。状态：隔离原生检查子集通过；S2 尚未完成，C02/P4 未通过。

## 本轮实现

新增 tools/c02_native_binding_probe.cpp，以本新仓库自己的 S1 夹具为起点，独立构建 EXE，保留 S1 源码、EXE 和既有证据。原生 resolve_binding 在调用 obs_source_update 前重新读取安装锚点，检查 UUID 与已绑定安装身份一致；通过 obs_source_enum_filters 枚举实际父源，要求恰有一个本产品测试滤镜，再读取其真实 settings 中 p4_filter_instance_id，并核对实际 source UUID 与请求四元组。

读取路径没有 ID 生成、补写或 update。缺失/格式错误/安装改变、产品 ID 缺失、同 ID 或不同 ID 的多滤镜、错误 source 均拒写。query 也调用只读 resolver，缺失 ID 时报告 product_id_missing_or_invalid，不修复、不赋予写许可。响应 binding 表示原已绑定目标，只有 resolver_status=exact 才证明本次这些局部检查匹配；不能将该 binding 当作新的当前有效绑定。

安装锚点由独立测试驱动在请求外创建到私有目录；执行端实际从该文件读取，不接受请求体指定安装路径。这证明文件读取/变化检查，**不证明**安装锚点 ACL、可信安装来源、抗篡改或原生认证。UUID 是身份标识，不是权限凭证。

## 预先执行卡与实验

[执行卡](../review/c02-native-binding-acceptance-v0-lab.csv)固定 10 项，正式状态仍 planned。两端均在自建嵌入式 libobs EXE 中执行，不启动 obs64.exe：

| 项目 | 结果 |
|---|---|
| 完整匹配且原生夹具显式许可 | 真实 update 一次，gain 变为 0.5，revision=1 |
| 安装锚点缺失 | installation_unavailable，零更新 |
| 安装 UUID 格式错误 | installation_invalid，零更新 |
| 安装锚点变为另一个 UUID | installation_changed，零更新 |
| settings 产品 ID 缺失 | product_id_missing_or_invalid，零更新 |
| 两个相同产品 ID 的滤镜 | filter_count，零更新 |
| 两个不同产品 ID 的滤镜 | filter_count，零更新 |
| 请求 source UUID 错误 | request_binding_mismatch，零更新 |
| 原生夹具报告上下文不可用 | context_unavailable，零更新 |
| query 时产品 ID 缺失 | 只读报告缺失，保存图里仍无 ID |

每端 RGBA8 sRGB、RGBA16F raw 各 10 项，共 20 项、2 次更新、18 次不更新。所有请求都带着不具授权作用的旧 trusted_can_write/ready 票据字段；许可仍只来自原生夹具。每次尝试后门禁恢复 blocked。

故障准备与 resolver 分离：测试夹具直接移除 settings ID 或创建多滤镜，保存实际绑定图后移除多余滤镜，再做像素读回。因此像素相同证明未获准命令没有改变原滤镜参数，**不证明**重复滤镜仍挂载时的最终叠加画面相同。query 最后一例不恢复 ID，final graph 证明没有查询补 ID。检查范围是指定父源上的产品滤镜数量，不证明跨所有源/所有集合的实例唯一性。

每例保留安装文件快照（缺失显式记录）、原始请求、原生响应、实际绑定图、update/callback 计数、独立 settings oracle 和 GPU raw buffer。离线验证器独立核对文件/源码/EXE 哈希、安装故障、滤镜数量/ID、请求目标、实际更新次数、query 未补 ID、逐字节不变和独立 CPU 像素误差。所有进程正常结束并销毁对象。

## 可粘贴命令

在 D:/Users/Administrator/Documents/yx-color-workbench 执行：

```powershell
./tools/build_gpu_identity_probe.ps1 -NativeBinding
python -B tools/run_c02_native_binding_probe.py --version 30 --run bind3
python -B tools/run_c02_native_binding_probe.py --version 33 --run bind3
python -B tools/verify_c02_native_binding_evidence.py --run bind3
python -B tools/verify_c02_native_write_guard_evidence.py --run guard1
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

bind3 已保留；重新执行运行器必须换未使用标签，验证器用对应标签。构建会覆盖本 S2a EXE，因此改源码后旧 manifest 与当前 EXE 的哈希不符是预期拒绝，旧实验目录不能被覆盖。bind1/bind2 是本轮迭代记录，最终依据 bind3。

原始输出：

```text
c02_binding_summary: obs=30, cases=20, actual_updates=2, nonmutating=18, obs64_launched=0
c02_binding_summary: obs=33, cases=20, actual_updates=2, nonmutating=18, obs64_launched=0
c02_binding_evidence: obs=30, cases=20/20, actual_updates=2, nonmutating=18, anchor_and_duplicate_rejected=True, missing_id_not_repaired=True, cpu_rgb_error=1, alpha_error=0
c02_binding_evidence: obs=33, cases=20/20, actual_updates=2, nonmutating=18, anchor_and_duplicate_rejected=True, missing_id_not_repaired=True, cpu_rgb_error=1, alpha_error=0
scope=C02_S2a_anchor_and_parent_filter_resolver; real_frontend_context_session_auth_CR12_CR16_and_C02_completion=unverified
Ran 16 tests in 0.011s
OK
```

S1 guard1 独立复核也仍为两端各 20/20。S2a EXE SHA256：5fcc26908e2699ca73e20d46b2f5470953e4b1caed88488b25ba545d365a056e。最终证据位于 review/runtime-private/c02-native-binding-{30,33}-bind3/result.json。

## 未验证与下一步

此 EXE 没有 OBS 前端，context 是原生夹具 UUID，context_available 是故障准备开关；这**不是**真实集合观察失效证据。没有将旧前端 probe 的缺 ID 自动生成行为接入写 resolver。下一段只做 S2b：建立真实前端 preload/save/event 观察 Adapter，把当前上下文、登记来源、集合副本冲突和失效代际接到同一守卫；观察不补身份，无法建立完整来源就 blocked。

S2b 在隔离前端中的加载/保存和 owner 调度方式仍需实现验证，不能把磁盘 JSON 或录制事件当成当前前端。跨线程强引用/失效竞态、CR12 在途目标改变、CR16 真正读取失败、会话认证、C01 保存生命周期整合、跨集合重复产品 ID、重启身份延续、预览和性能均未据本轮关闭。实验输入为 17×9 合成 SDR，不代表真实相机或 4K60。

本轮未提交/推送/安装，没有启动或操作客户 OBS，没有改写历史实验结论。18 项正式命令验收保持 planned。


## 2026-11-30 更新：C02-S2b

真实前端 preload/save/event Adapter 已在两端各通过 18 次隔离断言，含实际 scratch settings 更新及旧代际拒写。见 [本轮记录](75-c02-real-frontend-context-adapter.md)。仍未整合同一 GPU 执行入口，下一张仅 S2c。C02/P4 未通过，正式验收仍 planned；最新快照为 review/p4-closeout-worklist-c02-s2b-2026-11-30.csv。
