# 2026-11-29：继续登记隔离原型双端结果

## 结果

同一新构建探针 DLL 在 OBS 30.0.0 / 33.0.3 各完成 8 场景、104 项检查，合计 208 项。参数写入均为零，源数组与原夹具一致；原登记记录、检查点及其他集合未改。成功路径完整退出并重启后仍未确认，不能恢复普通调色写权限。

本轮以隔离夹具构造中断后的待对账状态，验证真实 OBS 前端元数据保存和重启行为；没有在继续登记执行途中再次注入中断，不是崩溃一致事务验证。生产完整身份、认证、revision 与并发保护仍未实现，P4 整体未通过。

## 实现与场景

新增 prototype_continue_registration.inc，复用只读恢复分类。执行端实验守卫拒绝测试客户角色、未确认意图和错误源 UUID；检查原记录、检查点哈希、旧/新 ID 关系以及新 ID 的已知目录唯一性。新 ID 必须是与旧 ID 不同的合法 UUID。

| 场景 | 结果 | 每端检查数 |
|---|---|---|
| pending：当前仍为旧 ID | 沿用原事务新 ID；保存前另留当前集合保护副本，实际保存并回读确认 | 14 + 重启 5 |
| saved：新 ID 已落盘 | 只对账和追加决策，不主动请求重复集合保存，不生成第三个 ID | 14 + 重启 5 |
| corrupt：登记损坏 | 拒绝，原证据和上下文不变 | 11 |
| missing：检查点缺失 | 拒绝 | 11 |
| tampered：检查点哈希不一致 | 拒绝 | 11 |
| divergent：当前 ID 不属于原事务 | 拒绝 | 11 |
| duplicate_new：新 ID 已被另一集合占用 | 拒绝，不按名称挑选 | 11 |
| no_registry：没有登记事务 | 拒绝，不能当作继续登记 | 11 |

成功后追加 decision.json，记录动作、新上下文、源 UUID、保护副本哈希和 awaiting_reconfirmation，再回读。原登记记录不被覆盖。普通参数命令始终由 recovery_pending 门禁拒绝；未释放写权限。

750ms 定时器只用于实验中的后续落盘观察，配合读取真实文件和唯一性检查；不是生产事务确认。若保存或决策记录失败，实验判据失败并保持恢复门禁，不自动回滚或切换路径。

## 构建、部署与实际命令

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_continue_registration_probe.py --version 30 --run r1
python -B tools/run_continue_registration_probe.py --version 33 --run r1
python -B tools/verify_continue_registration_evidence.py --run r1
```

复跑宿主使用新标签，不能覆盖证据。最后一条为可直接重跑的离线验收。运行器仅部署到两套 review/runtime-private 便携宿主、生成独立测试集合。构建和两端部署结果哈希：

```text
AC60155D0B2A3A157D80FCAC928FFED4B0635D06DC81C44E3C595E6241150499
```

## 自测输出原文

```text
continue_summary: obs=30, cases=8, checks=104, writes=0
continue_summary: obs=33, cases=8, checks=104, writes=0
continue_evidence: obs=30, cases=8/8, checks=104/104, parameter_writes=0, success_restart=unconfirmed
continue_evidence: obs=33, cases=8/8, checks=104/104, parameter_writes=0, success_restart=unconfirmed
same_dll_sha256=ac60155d0b2a3a157d80fcac928ffed4b0635d06dc81c44e3c595e6241150499
scope=isolated_metadata_continuation; mid_continuation_crash_atomicity=unverified
```

证据位于忽略目录 review/runtime-private/continue-{30/33}-r1-{场景}/，含 before.json、原登记/检查点或其 held 副本、continue.tsv、成功时的 pre-continue.json / decision.json / restart.tsv、result.json；另有每端汇总 continue-{版本}-r1-summary.json。源数组、原证据和其他集合不变在运行器每轮实际断言，离线校验另核对日志哈希、真实落盘身份和成功/拒绝结果。

## 回归

```powershell
python -B tools/run_adopt_current_probe.py --version 30 --run r2
python -B tools/run_adopt_current_probe.py --version 33 --run r2
python -B tools/verify_adopt_current_evidence.py --run r2
python -B tools/run_context_gate_probe.py --version 30 --run continueRegression1
python -B tools/run_context_gate_probe.py --version 33 --run continueRegression1
```

采用当前状态回归输出原文：

```text
adopt_evidence: obs=30, checks=27/27, writes=0, checkpoint_and_decision=valid, restart=unconfirmed
adopt_evidence: obs=33, checks=27/27, writes=0, checkpoint_and_decision=valid, restart=unconfirmed
same_dll_sha256=ac60155d0b2a3a157d80fcac928ffed4b0635d06dc81c44e3c595e6241150499
scope=scratch_scene_settings; production_identity_auth_revision_and_reconfirmation=not_implemented
```

正常登记门禁回归两端各 16/16，通过；原始 JSON 关键字段均为 checks_passed=16、checks_failed=0、actual_writes_applied=1、final_value=11、late_denied_value=22、original_collections_unchanged=true、normal_exit=true。它的单次显式测试写入不属于本轮继续登记流程。完整证据见 gate-{30/33}-continueRegression1/result.json。未将旧 DLL 的历史完整中断矩阵计入新 DLL 的测试数量。

## 限制与下一步

当前只对已知目录扫描，不能证明目录外无副本。测试角色不等于认证，当前源选择与完整滤镜身份尚有差距。检查、保存、决策追加不是原子事务；重试幂等和继续登记中再次崩溃尚未验证。已保存分支不主动调用 save，但 OBS 正常退出自身可能保存；没有声称整个宿主零磁盘写入。

下一步优先验证继续登记中的二次中断与重试：保护副本完成后、元数据落盘前后、决策记录前后中断，重新对账时仍不得产生第三个 ID、自动确认或修改画面。回滚确认点继续等待产品状态快照与 revision 原子事务能力。

客户 OBS 未操作；本轮未提交、未推送，未修改冻结契约。
