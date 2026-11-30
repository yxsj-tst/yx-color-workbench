# 2026-11-29：先建恢复点的显式恢复原型

## 结果

同一新构建 DLL 在隔离 OBS 30.0.0 / 33.0.3 各通过 40 项检查，双端合计 80 项。每端包括正常恢复 21 项、重启复核 10 项、提交后记录失败 9 项；其中每阶段复用 5 项既有恢复门禁检查，共 15 项/端，不把它们算作独立新恢复场景。

正常路径先保存并回读恢复前测试状态 a=33/b=44、revision=2；然后通过新的 restore1 命令应用目标快照 a=3/b=7，产生 revision=3。目标快照原 revision=0 没有被写回实时 revision。随后新工作确认点记录 revision=3，仍为 not_approved；原命令历史保留。即时重试和正常重启后显式重试只返回原回执，不产生第二次更新。

测试针对无画面效果的空场景状态容器，不是生产滤镜、客户交付恢复入口或 GPU 并发原子性证明。P4 整体仍未通过。

## 实现规则

新增 prototype_explicit_restore.inc，通过既有 expected revision 命令提交两个完整测试参数，而不是复制整份 OBS 集合或替换协议历史。

1. 要求显式测试就绪和技师确认；拒绝客户角色或未确认请求。
2. 对目标快照核对调用者指定的整文件 SHA256，解析后核对快照/参数 schema、算法、输入、上下文及源 UUID、参数必填/范围与内部 state_hash。目标快照只是一个已显式选中的工作确认点，不能自动成为批准或交付结果。
3. 新命令必须匹配实时 revision。提交前保存当前产品测试状态的恢复点，再读回验证身份、参数、revision 和摘要；失败时不提交。
4. 沿用已有命令端的整笔校验与回执查询；恢复更新生成更高 revision。只有已验证的同请求回执可重试返回，不能用目标快照的旧 revision 替换实时 revision。
5. 成功后创建并回读新的工作确认点；复用命令时验证已有工作确认点，不重写它。

恢复点和新工作确认点仍使用产品字段白名单，不含其他源设置、命令回执或整场景配置。夹具的 unrelated_probe_marker=must-not-export 未出现在两个点中。

## 失败必须区分提交前与提交后

**提交前拒绝：**未就绪、客户角色、未明确选择、目标文件哈希不一致、上下文/源/输入/schema 不匹配、参数摘要损坏、expected revision 已过期，以及恢复点保存失败。测试确认所有这些尝试都没有更新源状态，两个参数仍为 33/44、revision=2。

**提交成功后记录失败：**另一份独立夹具使新工作确认点路径不可写。命令已接受为 a=3/b=7、revision=3，随后报告记录失败，置实验 faulted 并撤销测试就绪；拒绝后续命令，保留已接受状态，不自动回滚。当前返回的失败/未知结果不能被 UI 解释成“OBS 完全没变”。

这个降级只在当前宿主生命周期内验证；还没有完成持久降级标记和重启后对账。不得声称这种失败已可在现场自动恢复。

## 构建与实际命令

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_explicit_restore_probe.py --version 30 --run r1
python -B tools/run_explicit_restore_probe.py --version 33 --run r1
python -B tools/verify_explicit_restore_evidence.py --run r1
```

重新启动宿主必须更换标签；最后一条是只读离线验收，可直接重跑。构建并部署到两套便携宿主的 DLL SHA256：

```text
4AAFD91C6CCCD0D9AACB8279D368170931B3488BEBF142D930542132BB1941D4
```

## 自测输出原文

```text
explicit_restore: obs=30, phase=apply, checks=21/21, updates=1, restored_revision=3
explicit_restore: obs=30, phase=restart, checks=10/10, updates=0, restored_revision=3
restore_summary: obs=30, checks=40, normal_restore_updates=1, retry_updates=0, postcommit_failure=preserve_live_and_block
explicit_restore: obs=33, phase=apply, checks=21/21, updates=1, restored_revision=3
explicit_restore: obs=33, phase=restart, checks=10/10, updates=0, restored_revision=3
restore_summary: obs=33, checks=40, normal_restore_updates=1, retry_updates=0, postcommit_failure=preserve_live_and_block
restore_evidence: obs=30, checks=40/40, normal_restore_updates=1, retry_updates=0, revision=2_to_3, postcommit_failure=preserve_live_and_block
restore_evidence: obs=33, checks=40/40, normal_restore_updates=1, retry_updates=0, revision=2_to_3, postcommit_failure=preserve_live_and_block
same_dll_sha256=4aafd91c6cccd0d9aacb8279d368170931b3488bebf142d930542132bb1941d4
scope=no_render_serialized_restore; crash_durability_renderer_atomicity_and_persistent_degraded_recovery=unverified
```

正常恢复与降级测试各用独立夹具，每端实际共两次更新，不能将 normal_restore_updates=1 理解为含降级夹具在内全轮只更新一次。所有后续重试均没有新更新。

## 证据及回归

忽略目录 review/runtime-private/restore-{30/33}-r1/ 保存 before.json、target.json 及五份负例、pre-restore.json、new-work.json、after-apply.json、apply/restart/degraded.tsv、降级恢复点和 result.json。目标快照及负例事先离线生成；原历史回执是明确的夹具标记，仅用来验证恢复不删除已有历史，不宣称它是本轮端点产生的真实旧命令。

运行器实际核对其他源/settings 不变、正常重启后结果与回执不变、快照哈希保持、恢复点日志先于更新日志。离线校验再核对字段、摘要与日志哈希。损坏负例的整文件 hash 是正确的，内部 state_hash 不正确，避免只测到外层文件校验。

在新 DLL 上回归 revision/命令基础原型：

```powershell
python -B tools/run_revision_transaction_probe.py --version 30 --run r2
python -B tools/run_revision_transaction_probe.py --version 33 --run r2
python -B tools/verify_revision_transaction_evidence.py --run r2
```

回归运行器输出原文：

```text
revision_summary: obs=30, checks=40, updates=2, retry_updates=0, corrupt_state_updates=0
revision_summary: obs=33, checks=40, updates=2, retry_updates=0, corrupt_state_updates=0
```

没有在新 DLL 上重跑所有登记/中断矩阵，历史证据继续按各自 DLL 哈希保留。没有证明严格生产参数类型验证、资源兼容、完整安装/滤镜身份、身份权限或路径别名防护；本轮单次同步 update 与串行拒绝测试不能替代渲染并发、断电和落盘原子性证据。

## 下一步

验证恢复过程中中断后的对账，尤其是“更新已接受但工作确认点尚未落盘”的跨重启降级状态：先读实际 revision/hash 和命令回执，禁止自动重放或补偿，直到能够明确区分未执行、已执行、结果未知。不能仅依赖当前进程的 faulted 布尔值。

客户 OBS 未操作；所有测试宿主正常退出。未提交、未推送，冻结契约未改。
