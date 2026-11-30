# C02-S1：执行端持有的原生写入守卫

2026-11-30。完成 C02 第一张卡的字段设计与首个可运行切片。C02 仍 partial_evidence，P4 未通过。

## 实测结果

OBS 30.0.0 / 33.0.3 各 20 用例（10 项 × RGBA8 sRGB / RGBA16F raw）。每端只有 2 次受信原生夹具许可的正例实际 update；其余 18 次不更新 settings/revision、callback 或 GPU 像素。默认 blocked 能阻止一条其他条件匹配的请求，即使实验票据声称 trusted_can_write=true / write_gate=ready 也不能打开守卫。

已许可正例实际 gain=0.5/revision=1，证明不是“写路径根本不能工作”的全拒绝实现。之后每个拒绝/只读用例保持该参数与原始 buffer，原生实际 update 次数不增加。8-bit RGB 相对独立 CPU 最大误差 1，half 与 alpha 为 0；阈值未改。独立核验与现有 16 项请求解析/接纳回归通过。

## 守卫与身份来源

新增 c02_native_write_guard_probe.cpp，不修改旧 C01 夹具。OwnerGate 及 lease/epoch/可观察/输入确认状态由原生执行器内部持有；请求中 legacy trusted_can_read/write/ready 字段不作为授权来源。显式 fixture 代码只为指定实验步骤准备许可/撤销/不可用状态，不从请求决定是否 armed。

每个 attempted submit 先检查执行端 lease/epoch 与 gate，再检查观察可用性、实际源/产品实例身份、输入/兼容声明和当前 revision。只有这些检查通过才调用 obs_source_update；该次许可随后消耗，gate 回到 blocked。接受结果在实际 tick/callback/读回完成后记录，不以 Python 内存状态替代。

新建测试 GPU 滤镜时使用系统 UUID 生成并存入 p4_filter_instance_id，读取时取 settings，不再用 OBS 滤镜 UUID 代理。initial/final 实际保存图的产品 ID 一致，并与 getter 返回的 OBS 滤镜 UUID 不同。只证明本次初始化/观察/序列化，不代表重启、复制冲突、缺 ID 加载或完整前端绑定已通过；这些仍属于 S2。

## 用例与可观察范围

- WS01：server 默认 blocked，合法请求不能写入。
- WS02：仅原生私有夹具授权一个正例，确实 update 一次。
- WS03：请求自行增加 role/can_write/ready 字段，被严格 codec 拒绝，不能驱动写入。
- WS04/05：实际 source UUID / settings 产品实例 ID 不符，已准备的原生许可也不允许写入。
- WS06：base revision 过期，零变更。
- WS07：内部 lease/epoch 撤销后拒绝；这是夹具撤销，不是实际传输身份失效测试。
- WS08：注入观察不可用，控制响应 settings=null，不返回旧缓存；测试 oracle 单独保留实际参数，验证画面没有被改。
- WS09：注入输入未确认，拒写，保留最后有效参数。
- WS10：query 不建立或刷新许可，也不 update。

WS05 本轮只验证错误 ID，多滤镜/重复实例歧义留 S2。WS08 是故障模型，不冒充 CR16 的实际瞬时读取失败。测试序列在同一源/滤镜上运行；各步骤的必要前提由显式 fixture 重置，后续步骤恢复 lease/armed 是测试准备，不是产品自动重新授权策略。

## 可复核命令与输出原文

新仓库根目录 PowerShell，重跑换新 run 名：

```powershell
.\tools\build_gpu_identity_probe.ps1 -NativeWriteGuard
python -B tools/run_c02_native_write_guard_probe.py --version 30 --run guard1
python -B tools/run_c02_native_write_guard_probe.py --version 33 --run guard1
python -B tools/verify_c02_native_write_guard_evidence.py --run guard1
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

输出摘要原文：

```text
c02_guard_summary: obs=30, cases=20, actual_updates=2, nonmutating=18, obs64_launched=0
c02_guard_summary: obs=33, cases=20, actual_updates=2, nonmutating=18, obs64_launched=0
c02_guard_evidence: obs=30, cases=20/20, actual_updates=2, nonmutating=18, default_blocked=True, client_claims_cannot_arm=True, product_id_not_OBS_uuid=True, unavailable_observation_null=True, cpu_rgb_error=1, alpha_error=0
c02_guard_evidence: obs=33, cases=20/20, actual_updates=2, nonmutating=18, default_blocked=True, client_claims_cannot_arm=True, product_id_not_OBS_uuid=True, unavailable_observation_null=True, cpu_rgb_error=1, alpha_error=0
scope=C02_S1_private_native_owner_guard; real_frontend_context_session_auth_CR12_CR16_and_C02_completion=unverified
................
----------------------------------------------------------------------
Ran 16 tests in 0.012s

OK
```

新增 EXE SHA256：9daaf1bd852f67caecbabf7a3d25b53cd17a2b7f8e1bf0eb96c2d8bf9c07a96d。review/runtime-private/c02-native-guard-{30,33}-guard1/result.json 固定 EXE/effect/运行库、执行卡及源码哈希；保留每条原始请求、私有票据、原生 gate 状态、实际 update/callback、initial/final 图与 raw buffer。另存 oracle 仅用于离线证明不可观察时参数/像素仍未变化，不作为控制观察回显。

独立验证器不执行请求或调用运行驱动的 CPU 参考，重查阶段顺序、实际文件哈希、不同产品/OBS UUID、原生许可与 update 计数、null 观察、逐字节不变性和独立 CPU 数学。

## 接下来的唯一切片

下一张只做 S2：将真实安装锚点/当前前端集合上下文及持久产品实例绑定观察接到 GPU resolver。首先复用既有完整身份探针的字段/唯一性规则，拒绝未知、缺失和歧义，不在 query 中补 ID；不同时实现会话鉴权、预览或全部在途竞态。

S1 没有原生管道认证：installation/context 仍是实验固定标识，lease 由受信夹具准备，业务请求仍是 scratch→gain 映射；文件邮箱不是正式写 IPC。当前主循环串行，未证明真实 UI/video owner 跨线程竞争、CR12 在途目标变化、CR16 实际临时读取失败或生产全局写入口。C01 proof/publisher 未重写，也未据本轮宣称 S1 已接入全部 C01 保存生命周期。

本轮构建并实际运行新隔离 EXE，未提交、推送、安装，未操作客户 OBS。C02 和 P4 均未整体通过；18 项正式命令验收仍 planned。


## 2026-11-30 更新：C02-S2a

安装锚点与实际父源滤镜 resolver 子集已补双端隔离证据，见 [本轮记录](74-c02-native-binding-resolver-results.md)。真实前端仍未接入，S2/C02/P4 未通过。最新进度快照为 review/p4-closeout-worklist-c02-s2a-2026-11-30.csv；18 项正式验收仍 planned。下一步仅 S2b 前端上下文 Adapter。
