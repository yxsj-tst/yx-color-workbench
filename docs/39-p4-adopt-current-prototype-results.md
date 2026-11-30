# 2026-11-29：采用 OBS 当前状态的隔离原型

## 结果与范围

OBS 30.0.0 / 33.0.3 使用同一新构建 DLL，两端各通过采用阶段 18 项和完整退出后重启阶段 9 项，共 54 项。采用阶段与重启阶段都没有调用成功的参数写入，整个源数组及上下文与离线夹具一致。旧损坏证据保持原字节，新工作确认点和决策记录在重启后保持原哈希，状态仍为 awaiting_reconfirmation。

实现只捕获空场景的 scratch settings，不是正式产品确认点或可交付备份。生产完整身份、输入解释、认证、revision、事务幂等和并发未实现；没有实现恢复写权限的 resolved 路径。不能把本轮通过扩大为人工恢复全流程通过，P4 整体仍未通过。

## 实现行为

- 新增 prototype_adopt_current.inc，仅由隔离前端探针包含；没有改旧项目或客户插件。
- 在恢复门禁已关闭时接受明确的测试技师意图，校验当前上下文唯一、上下文/源 UUID 和已观察测试值一致。
- 读取当前 settings 写出新的工作确认点，再写决策记录（动作、上下文、源 UUID、检查点路径/哈希、awaiting_reconfirmation），回读校验。成功也不释放恢复门禁或确认输入。
- 测试客户角色、缺确认、错误上下文/源、测试值陈旧时拒绝；检查点保存失败和决策保存失败时保持门禁。决策失败产生的孤立检查点保留为证据，不删除或假装成功。
- 重启先恢复到禁止写入状态，验证检查点及决策，普通写入继续被拒绝。缓存 ready 标志不能绕过恢复门禁。

角色字符串是测试输入，不是认证；单个测试值不是完整 state_hash。记录路径的存在检查也不是并发排他或持久化事务。这些限制必须在进入生产路径前另行实现和验证。

## 验收覆盖

对应设计清单 MR02/MR03/MR04/MR05/MR06/MR08 的部分原型范围：权限拒绝、缓存状态防绕过、陈旧测试票据拒绝、旧证据损坏时建立新工作起点、保存失败保持禁止写入、重启后未确认。没有把 review/p4-manual-recovery-acceptance.csv 的正式场景标记为生产通过。

未知身份/多上下文冲突有执行守卫，但本轮未专门注入重复上下文场景。输入语义、全部 settings 的并发改变、真实滤镜、断电和决策写入中断未测。采用状态不会批准画面，也不恢复旧撤销历史。

## 构建、部署与命令

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_adopt_current_probe.py --version 30 --run r1
python -B tools/run_adopt_current_probe.py --version 33 --run r1
python -B tools/verify_adopt_current_evidence.py --run r1
```

以上是实际命令；重新启动宿主须用新 --run 标签，离线验收可直接重跑最后一条。运行器只在 review/runtime-private 下部署 DLL 并创建唯一测试集合，不连接现有 OBS。测试字段 37 仅在启动前写入离线夹具。

构建输出生成 prototype_frontend_events.c DLL，SHA256：

```text
3B92D884C18A5D02123237B0931A3B5B47D01CFB139062E02F2C625BD722921D
```

两端实际加载结果的 DLL 哈希一致。各测试宿主正常退出；最终进程检查仅见原客户 OBS PID 30748。

## 自测输出原文

```text
adopt_current: obs=30, phase=adopt, checks=18/18, writes=0, sources_and_evidence=preserved
adopt_current: obs=30, phase=restart, checks=9/9, writes=0, sources_and_evidence=preserved
adopt_current: obs=33, phase=adopt, checks=18/18, writes=0, sources_and_evidence=preserved
adopt_current: obs=33, phase=restart, checks=9/9, writes=0, sources_and_evidence=preserved
adopt_evidence: obs=30, checks=27/27, writes=0, checkpoint_and_decision=valid, restart=unconfirmed
adopt_evidence: obs=33, checks=27/27, writes=0, checkpoint_and_decision=valid, restart=unconfirmed
same_dll_sha256=3b92d884c18a5d02123237b0931a3b5b47d01cfb139062e02f2c625bd722921d
scope=scratch_scene_settings; production_identity_auth_revision_and_reconfirmation=not_implemented
```

证据目录 review/runtime-private/adopt-{30/33}-r1/ 含 before.json、旧损坏记录、work-checkpoint.json、其孤立副本、decision.json、adopt.tsv、restart.tsv、result.json。各次记录不覆盖历史。离线校验核对持久证据与日志；源数组及其他集合不变由运行器在两次宿主退出后实际断言。

## 既有路径回归

```powershell
python -B tools/run_context_gate_probe.py --version 30 --run adoptRegression1
python -B tools/run_context_gate_probe.py --version 33 --run adoptRegression1
python -B tools/run_registration_recovery_probe.py --version 30 --run adoptRegression1 --case corrupt_registry --interrupt-mode terminate
python -B tools/run_registration_recovery_probe.py --version 33 --run adoptRegression1 --case corrupt_registry --interrupt-mode terminate
```

正常登记门禁两端各 16/16、applied=1（原正常门禁场景有一次显式测试写入，不属于采用当前状态测试）。原始 JSON 两端关键字段为 checks_passed=16、checks_failed=0、actual_writes_applied=1、final_value=11、late_denied_value=22、original_collections_unchanged=true、normal_exit=true，完整输出在 gate-{30/33}-adoptRegression1/result.json。

损坏登记恢复输出原文：

```text
recovery_case: obs=30, case=corrupt_registry, status=registration_corrupt, checks=5/5, writes=0
recovery_summary: obs=30, cases=1, checks=5, writes=0
recovery_case: obs=33, case=corrupt_registry, status=registration_corrupt, checks=5/5, writes=0
recovery_summary: obs=33, cases=1, checks=5, writes=0
```

没有在新 DLL 上重跑完整八场景矩阵；之前 termMatrix1 的 80/80 仍是旧 DLL 的历史结果，不能冒充本次全矩阵通过。

## 下一步

继续登记的隔离路径：旧 ID 时只沿用原事务的新 ID；已落盘新 ID 时只对账，不重复生成 ID 或改参数；成功后保持未确认。先覆盖完整证据、缺失/损坏、重复 ID 和重启边界，再考虑回滚。正式回滚依赖产品确认点与 revision/原子事务，不能用整集合文件恢复代替。

客户 OBS 未操作，未安装到客户插件目录，未提交、未推送；冻结契约未改。
