# P4 恢复资源注册与保护点接纳

日期：2026-11-30。完成实验资源注册 → 严格恢复请求 → 隔离 OBS 保护点复核 → 整数状态恢复。本轮不提交，不安装或操作客户 OBS；P4 整体未通过。

## 实现范围

`restore_resource_registry.py` 是可信测试服务的进程内资源目录。注册目标快照和保护点时检查完整身份、实验 schema/算法/输入解释、整数类型/范围、revision 和状态摘要。目标与保护点用途分开，禁止同文件/硬链接重复注册；只允许自有目录内路径，并检查 symlink/Windows reparse 组件。注册和准备批次时检查内容摘要，资源变化/缺失时拒绝，不自动修复或重建。

严格请求新增实验动作 restore_scratch，payload 只有 target_resource_id、target_sha256、protection_resource_id、protection_sha256。请求不能指定路径、角色、确认标志或输出文件。服务端根据注册记录解析路径，为 scoped command_id 分配固定 intent/working 路径；目录只由可信测试调用侧选择。资源 ID 及两份内容摘要均进入请求语义摘要，Python/C 独立计算并比对。

既有整数内存分发器显式拒绝 restore_scratch，防止缺少资源层时把恢复当作普通 set 执行。普通文件网关即使严格解析了恢复请求，缺少资源信封也无法通过 C 端资源门禁。

OBS 执行侧重新读取实际身份和状态，打开目标/保护点文件并在恢复期间阻止普通文件写入，再核对文件摘要和注册用途。复用既有显式恢复核心：保护点必须与当前参数和 base revision 一致；先有合法保护点及 intent，才允许更新参数。更新参数和回执使用新语义摘要，工作快照在接受后生成。旧调用入口保持旧摘要和行为。

确认仍来自可信隔离测试会话，不来自请求；没有生产用户身份、客户恢复权限或确认 UI。trusted pinned 文件网关仍是测试设施，资源目录没有生产 ACL、持久目录事务或恶意本机管理员隔离保证；路径检查不构成抵御所有并发替换的操作系统沙箱。

## 结果语义

正常恢复只报告 accepted/pending，重复命令返回已有结果，不重复更新参数；同 ID 不同资源意图拒绝，不覆盖原回执。查询不会生成保护点、intent、工作快照或回执。

工作快照失败发生在参数已接受之后：响应 outcome=unknown、execution_status=accepted、persistence_status=unknown，保留已知结果 revision/hash，write_gate=blocked。后续查询仅凭滤镜回执仍可说明运行时 accepted，不能说明保护/工作证据完整，更不能升级为 committed。完整恢复状态重建尚未接入此入口。

本次提交被拒绝只表示本次未接纳，不证明该 command_id 在历史上从未执行。当前资源目录只存在于控制进程内；控制进程重启后不能凭目录扫描自动授予资源身份或重放命令。

## 验证证据

资源层 8 组测试通过，覆盖路径/权限白名单、跨身份/错误解释/错误类型、重复键及非有限数、未知/错误用途/变化/缺失资源、硬链接别名、稳定重试路径和无资源后端拒绝。原请求 16 组和响应 9 组测试回归通过。

OBS 30.0.0、33.0.3 各 11 个场景、16 条执行响应、2 次实验参数更新。每个场景另有一个只读预热响应，用于核对 OBS 自动补齐元数据前后原有字段不变；预热不计入 16 条执行响应。

| 场景 | 每端执行响应 | 每端参数更新 |
|---|---:|---:|
| 正常恢复、重试、查询、资源冲突、再查询 | 5 | 1 |
| stale base | 1 | 0 |
| 保护点参数不符 | 1 | 0 |
| 保护点 revision 不符 | 1 | 0 |
| 准备后目标文件内容变化 | 1 | 0 |
| 准备后保护点内容变化 | 1 | 0 |
| 准备后目标文件缺失 | 1 | 0 |
| 准备后保护点缺失 | 1 | 0 |
| 接受后工作快照失败及查询 | 2 | 1 |
| intent 写入失败 | 1 | 0 |
| 会话没有写权限 | 1 | 0 |

非产品源字段、旧 existing-history 回执、原场景文件、安装锚点与身份请求均核对保留。拒绝场景比较完整产品状态不变。工作快照失败测试保留真实接受后的状态，不自动补偿。

共享 C 代码改动后，普通请求入口重新跑两端各 8 阶段、35 响应；旧恢复/保存确认 success 两端各 31 检查通过，查询零更新。上述是本轮同一新 DLL 下的回归，不使用旧 DLL 的历史绿灯替代。

DLL SHA256：`5076db289fb10b268ade50173214103f2e34e2c34d566141267c02aa1cfc774c`。已经构建并部署到两个私有 portable 宿主。

首次单场景 resourceFirst1 在恢复、响应检查通过后，由测试脚本把字符串路径传给 Path 辅助函数而中止；已修正测试脚本类型，保留该证据，完整运行使用 resource1。没有修改产品判据或覆盖旧证据。

## 可粘贴验收命令

在新仓库根目录执行。实际宿主运行的 resource1/resourceRegression1 为本轮已存在证据名；再次运行应换新名字，脚本拒绝覆盖。

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/test_restore_resource_registry.py
python -B tools/test_command_request_dispatch.py
python -B tools/test_command_result_codec.py
python -B tools/run_restore_resource_probe.py --version 30 --run resource1
python -B tools/run_restore_resource_probe.py --version 33 --run resource1
python -B tools/verify_restore_resource_evidence.py --run resource1
python -B tools/run_request_dispatch_probe.py --version 30 --run resourceRegression1
python -B tools/run_request_dispatch_probe.py --version 33 --run resourceRegression1
python -B tools/verify_request_dispatch_evidence.py --run resourceRegression1
python -B tools/run_persistence_confirm_probe.py --version 30 --run resourceRegression1 --case success --full-identity --emit-results
python -B tools/run_persistence_confirm_probe.py --version 33 --run resourceRegression1 --case success --full-identity --emit-results
```

自测输出原文（省略逐项测试名和场景日志）：

```text
Ran 8 tests in 0.031s

OK
Ran 16 tests in 0.012s

OK
Ran 9 tests in 0.007s

OK
negative_response_variants=27
restore_resource_summary: obs=30, cases=11, responses=16, updates=2, negative_updates=0
restore_resource_summary: obs=33, cases=11, responses=16, updates=2, negative_updates=0
restore_resource_evidence: obs=30, cases=11, responses=16, updates=2, negative_updates=0, work_failure_preserves_acceptance=True
restore_resource_evidence: obs=33, cases=11, responses=16, updates=2, negative_updates=0, work_failure_preserves_acceptance=True
same_dll_sha256=5076db289fb10b268ade50173214103f2e34e2c34d566141267c02aa1cfc774c
scope=resource_admission_and_runtime_restore; committed_recovery_ipc_auth_power_loss=unverified
request_dispatch_summary: obs=30, phases=8, responses=35, updates=2, query_retry_negative_updates=0
request_dispatch_summary: obs=33, phases=8, responses=35, updates=2, query_retry_negative_updates=0
request_dispatch_evidence: obs=30, phases=8, responses=35, updates=2, historical_revision=3/observed=4, query_retry_negative_updates=0
request_dispatch_evidence: obs=33, phases=8, responses=35, updates=2, historical_revision=3/observed=4, query_retry_negative_updates=0
same_dll_sha256=5076db289fb10b268ade50173214103f2e34e2c34d566141267c02aa1cfc774c
scope=trusted_pinned_file_gateway_and_actual_scratch_filter; ipc_auth_power_loss_and_color=unverified
persistence_case: obs=30, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=30, cases=1, checks=31, query_updates=0
persistence_case: obs=33, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=33, cases=1, checks=31, query_updates=0
```

私有证据：`review/runtime-private/restore-resource-{30,33}-resource1-{case}/`，含批次、响应、前后场景、资源、intent/工作快照及摘要；离线校验器检查摘要、请求/响应关联、未知但已执行的状态，以及源字段保留。

回归证据名为 resourceRegression1。git diff --check 无输出；当前文件仍未跟踪，该命令不涵盖未跟踪文件，运行/构建证据如上。

## 剩余边界与下一步

18 项正式验收仍 planned。尚未证明生产恢复权限、运行中外部修改、控制进程崩溃后的资源目录恢复、新恢复入口的保存完成/中断对账、断电耐久性和真实调色。

下一步将资源注册证据与新请求摘要接入只读重连对账和保存确认，明确目录丢失、保护点/intent/工作快照缺失时的状态；不自动重建资源身份、不重放、不自动放行写入。正式 IPC 随后单独推进。

## 2026-11-30 更新：服务层对账与保存确认

已在实验服务层实现上述证据对账与显式保存确认，见[新入口对账记录](53-p4-resource-recovery-save-confirmation.md)。可信 ticket 摘要和重启来源仍由测试调用侧提供，尚无生产信任目录；不改变本页对生产权限、断电及正式验收的限制。
