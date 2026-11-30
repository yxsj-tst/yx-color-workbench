# 2026-11-29：产品状态快照与 revision 命令基础原型

## 本轮结果

OBS 30.0.0 / 33.0.3 使用同一新 DLL，各完成提交、正常重启、损坏状态三个阶段，共 40 项检查；双端合计 80 项。每端只有两笔有效测试更新，revision 从 0 到 1 再到 2。即时重试、较旧命令重试、重启后旧命令重试均不增加 revision 或更新状态。旧 revision、无效第二字段、同 ID 不同请求、错误上下文/源/输入或测试客户角色均拒绝。

这里的 40 项包含每个阶段复用的 5 项恢复门禁检查（每端共 15 项），不是 40 个独立新命令场景。它是 no-render 状态容器的串行命令原型，**不证明实际滤镜渲染并发、进程中断或断电的原子性**。P4 整体仍未通过。

## 状态与快照范围

新增 prototype_revision_transaction.inc，在隔离空场景 settings 的 yx_p4_product 对象中保存两个整数测试参数 a/b、测试 schema/算法/输入声明、revision、state_hash 和命令回执。不是正式调色参数，不属于旧项目 params.json，也没有像素效果或真实产品滤镜实例。

原型参数范围 0–100、初值 a=3/b=7 仅是本实验显式夹具。没有猜测或修改任何产品默认值。状态摘要采用固定字段顺序的 ASCII 规范串加 SHA256，包含参数 schema、no-render 算法、测试输入声明与全部两个测试参数。revision 和命令回执是事务元数据，不混入参数状态摘要。

工作确认点文件只允许这些字段：

```text
schema, approval, context, source_uuid, algorithm, input,
parameter_schema, state_hash, observed_revision, params{a,b}
```

快照记录初始 revision=0、a=3/b=7，approval=not_approved；不导出整集合、其他源 settings 或命令回执。夹具特意放入 unrelated_probe_marker=must-not-export，运行器检查快照字段白名单及该标记未泄漏。无 LUT 等外部资源，不能据此宣称真实资源版本兼容已验证。快照元数据完整性、签名/真实性及应用验证仍待实现。

## 命令流程

1. 校验显式测试就绪标志、测试角色、当前上下文唯一、上下文及源 UUID、输入声明和所有参数范围。
2. 读取当前完整测试参数，校验必填值存在、非负 revision、算法/schema/输入声明和 state_hash。
3. 命令回执按 command_id 查询。相同 ID 与请求摘要匹配时返回原回执，不更新状态；摘要不匹配拒绝。请求摘要覆盖目标上下文/源、输入、base revision 和两项参数。
4. 新命令须 expected revision 等于当前 revision；溢出拒绝。先深复制状态及外层 settings，构造两参数、revision+1、摘要和新回执，然后单次 obs_source_update；不先修改源共享 settings。
5. 回读两项参数、revision 与摘要。失败进入实验 faulted，禁止后续命令，不自动补偿或假装成功。

历史回执例：c1 提交到 revision=1，c2 提交到 revision=2，之后重试 c1 返回其原 revision=1，但当前状态仍为 revision=2、a=33/b=44。原回执不是“当前状态”，后续客户端必须另读实时状态，不能把较旧回执当作画面回退。

命令回执随源 settings 的正常保存与重启恢复；本轮只保存两个测试回执，没有正式容量/保留策略、生产认证、安装与滤镜完整身份、网络传输或 command_id 的生产分配规则。重连不自动就绪；重启测试先验证命令被拒绝，再通过显式测试动作允许查询旧回执。普通恢复门禁仍独立保持关闭。

## 构建与实际命令

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_revision_transaction_probe.py --version 30 --run r1
python -B tools/run_revision_transaction_probe.py --version 33 --run r1
python -B tools/verify_revision_transaction_evidence.py --run r1
```

复跑宿主须更换标签。最后一条为可直接重跑的只读验收。探针使用 OBS 30 公共 API 动态解析，没有 Qt 私有接口；新增解析 obs_data_get_json、obs_data_create_from_json 和 obs_data_has_user_value。

构建并实际部署到两套便携宿主的 DLL SHA256：

```text
697F3866805398EBF2E3EB73753BF10B33269618AFE650223500A392F0B4B26C
```

## 原始输出

```text
revision_transaction: obs=30, phase=apply, checks=23/23, updates=2, revision=2
revision_transaction: obs=30, phase=restart, checks=10/10, updates=0, revision=2
revision_summary: obs=30, checks=40, updates=2, retry_updates=0, corrupt_state_updates=0
revision_transaction: obs=33, phase=apply, checks=23/23, updates=2, revision=2
revision_transaction: obs=33, phase=restart, checks=10/10, updates=0, revision=2
revision_summary: obs=33, checks=40, updates=2, retry_updates=0, corrupt_state_updates=0
revision_evidence: obs=30, checks=40/40, accepted_updates=2, retries_and_corrupt_updates=0, checkpoint=product_only_unapproved
revision_evidence: obs=33, checks=40/40, accepted_updates=2, retries_and_corrupt_updates=0, checkpoint=product_only_unapproved
same_dll_sha256=697f3866805398ebf2e3eb73753bf10b33269618afe650223500a392f0b4b26c
scope=serialized_no_render_scratch_state; renderer_concurrency_crash_durability_and_real_filter_identity=unverified
```

损坏状态使用另一份启动前构造的隔离夹具，故意破坏 state_hash；该阶段 7 项检查、零更新，不生成快照，源数组不变。没有在运行中的源里注入损坏。

证据位于忽略目录 review/runtime-private/transaction-{30/33}-r1/，包含 before.json、after-apply.json、product-checkpoint.json、apply/restart/corrupt.tsv 与 result.json。回读记录了每端两次实际更新；其他源及其他 settings 均保持。离线校验核对快照白名单、摘要、日志哈希和原始输出；正常重启后源与回执保持由运行器实际断言。

## 回归与剩余边界

新 DLL 上重新执行采用当前状态两端回归，各 27/27、零写入、重启未确认：

```powershell
python -B tools/run_adopt_current_probe.py --version 30 --run r3
python -B tools/run_adopt_current_probe.py --version 33 --run r3
python -B tools/verify_adopt_current_evidence.py --run r3
```

本轮没有在新 DLL 上重跑完整继续登记/中断矩阵，旧哈希的结果继续保留为历史证据，不计入本轮。同步单次 source_update 与串行拒绝测试不证明 GPU 或其他线程从未观察到中间状态，也不证明接受回执之后立刻中断时落盘已完成；缺少 journal 失败的降级和故障注入验证。测试参数尚非严格生产 schema 类型校验，命令回执防篡改/资源兼容/并发仍未完成。

下一步在此基础上实现显式恢复的最小路径：先创建当前状态恢复点，再以新的 command_id 和当前 revision 应用已验证测试确认点；恢复只能生成更高 revision，不能倒回快照里的旧 revision 或替换回执历史。恢复点保存失败、快照损坏、身份/输入不匹配或 revision 已变化均须在写入前拒绝。

客户 OBS 未操作，结束时只见原客户 OBS PID 30748。未提交、未推送，冻结契约未改。
