# 2026-11-29：继续登记的二次中断与重试

## 发现与修正

先在 OBS 30 上构造真实失败：保护副本完成后以自进程 TerminateProcess(77) 中断，重启重试被旧实现的 CopyFile(..., TRUE) 拒绝，因为保护文件已存在。失败证据 continue-30-retryRed1-pending/ 保留，未改判据。

失败输出原文（日志第三列摘要）：

```text
gate_check_FAIL continue_expected_decision
continue_summary passed=10 failed=1 applied=0
AssertionError
```

修正为可验证复用：保护副本配套追加 receipt，记录副本哈希、原登记文件哈希、测试源 UUID 和测试值。只有关联一致且回读通过，才允许同一事务复用保护文件；原保护文件不覆盖。已有有效决策时只对账，不重写决策、不重复保存元数据、不产生第三个 ID。损坏或缺少校验信息则拒绝，保持恢复门禁。

这是隔离探针的步骤级重试改进，不是生产事务幂等/认证实现；没有 command_id 服务端去重、完整 state_hash 或持久化原子日志。

## 双端结果

同一新 DLL 在 OBS 30.0.0 / 33.0.3 分别验证：

| 中断点 | 已完成操作 | 重试结果 |
|---|---|---|
| continue_protected | 保护副本与 receipt 均写完并回读 | 复用原保护文件，继续原新 ID |
| continue_save_requested | 已请求保存原事务新 ID | 按实际磁盘旧/新 ID 对账，不生成第三个 ID |
| continue_saved | 已回读确认新 ID 落盘，决策尚未写入 | 不再保存元数据，补决策 |
| continue_decision_saved | 决策已写完 | 验证已有决策，只对账，不重写 |

每个中断运行返回 77、无正常 module_unload；随后重试正常退出并有 14 项通过，再次重启 5 项通过，参数写入始终为零。每端 4 场景、76 项；双端共 8 个中断重试场景、152 项。

另在每端分别破坏保护副本、receipt、决策记录后重试：每端 3 个拒绝场景、33 项；双端共 6 场景、66 项。拒绝时不改变源参数、不换成第三个 ID，不覆盖损坏输入。有效情况下保护/receipt/原登记/检查点及已有决策的哈希保持；原源数组和其他集合保持。

指定中断点均位于完整步骤后，不涵盖文件写到一半、CopyFile 后 receipt 尚未完成、物理断电、目录并发或其他进程修改。保护文件存在但 receipt 不完整时当前代码停止，不自动重建或覆盖它；该人工处理分支尚未实现。整体 P4 仍未通过。

## 构建与实际验收

最终 DLL 构建并部署到两套隔离宿主，SHA256：

```text
CEBEEE214A7301ED3C422A755FC35567362E8FA630E35D926F15E0678EA5D17B
```

可直接粘贴的离线验收命令：

```powershell
python -B tools/verify_continue_retry_evidence.py
python -B tools/verify_continue_registration_evidence.py --run r2
```

实际输出原文：

```text
continue_retry_evidence: obs=30, interrupted_retries=4/4, checks=76/76, corrupt_retry_rejections=3/3, rejection_checks=33/33, parameter_writes=0
continue_retry_evidence: obs=33, interrupted_retries=4/4, checks=76/76, corrupt_retry_rejections=3/3, rejection_checks=33/33, parameter_writes=0
same_dll_sha256=cebeee214a7301ed3c422a755fc35567362e8fa630e35d926f15e0678ea5d17b
scope=self_process_termination_at_completed_steps; atomicity_power_loss_and_concurrency=unverified
continue_evidence: obs=30, cases=8/8, checks=104/104, parameter_writes=0, success_restart=unconfirmed
continue_evidence: obs=33, cases=8/8, checks=104/104, parameter_writes=0, success_restart=unconfirmed
same_dll_sha256=cebeee214a7301ed3c422a755fc35567362e8fa630e35d926f15e0678ea5d17b
scope=isolated_metadata_continuation; mid_continuation_crash_atomicity=unverified
```

后四行是旧八场景在新 DLL 上的回归，每端仍为 104 项。其输出中的 atomicity 未验证指完整执行原子性，不否定本页四个指定中断节点的运行证据。未把采用当前状态或正常登记门禁的旧 DLL 结果计入本轮数字。

## 复现命令与证据位置

完整矩阵实际使用标签 retryMatrixprotected、retryMatrixsaverequested、retryMatrixsaved、retryMatrixdecisionsaved；损坏重试为 retryBadprotection、retryBadreceipt、retryBaddecision，两端分别运行。复跑必须用新标签：

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_continue_registration_probe.py --version 30 --run newRetryProtected --interrupt-at continue_protected
python -B tools/run_continue_registration_probe.py --version 33 --run newRetrySaved --interrupt-at continue_saved
python -B tools/run_continue_registration_probe.py --version 33 --run newRetryBadReceipt --interrupt-at continue_protected --retry-tamper receipt
```

runner 在同一唯一测试集合上执行中断、重试、成功后的再次重启，核对退出码、原始日志、原源状态、预期上下文与证据哈希。错误证据是复制备份后有意损坏，用于拒绝路径，不是把失败输入修成通过。

完整原始证据位于忽略目录 review/runtime-private/continue-{30/33}-{标签}-pending/：interrupted.tsv、continue.tsv、成功时 restart.tsv、原登记/检查点、pre-continue.json 与 receipt、decision.json、result.json。retryRed1 的初次失败，以及修正后 retryProtect1 的首轮成功独立保留，不混入完整矩阵数字。一次带下划线标签的启动被 CLI 校验拒绝，未运行宿主，后续改用合法标签。

## 下一步

为显式回滚建立产品状态快照与 revision/原子命令的最小原型；当前整集合保护副本只用于隔离登记实验，不能当作正式调色确认点恢复。完整滤镜身份、生产认证、并发和写入中途持久化边界仍需独立验证。

客户 OBS PID 30748 未操作；结束时查询只见该客户 OBS，无测试宿主残留。未提交、未推送，未改冻结契约。
