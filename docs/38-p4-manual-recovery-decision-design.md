# P4 人工恢复决策：状态转换与验收设计

日期：2026-11-29。状态：待原型验证的工程设计；不修改已冻结 v0 契约，不代表恢复操作已实现或可现场使用。

依据：[身份绑定契约](14-session-camera-source-binding-contract.md)、[确认点与恢复契约](15-checkpoint-undo-and-crash-recovery-contract.md)、[兼容迁移契约](16-version-compatibility-and-migration-contract.md)。前置证据为双端中断恢复 80/80 和原路径 DLL 覆盖成功；这些证据不覆盖本页的人工操作。

## 1. 三条路径各自解决什么

| 人工选择 | 作用 | 可以改什么 | 不能隐含批准什么 |
|---|---|---|---|
| 采用 OBS 当前状态 | 放弃自动重放旧工作历史，以当前有效产品状态建立新工作起点 | 新工作确认点、恢复决策记录；需要时另走显式重绑 | 不确认最终画面、不生成交付备份、不自动继承旧撤销历史 |
| 继续登记 | 完成之前已明确发起但中断的副本身份登记 | 本产品上下文元数据与登记记录 | 不改调色值、不确认输入、不沿用旧绑定的写权限 |
| 回滚有效确认点 | 显式恢复目标产品滤镜的已验证状态 | 仅当前精确身份下的产品参数与所需自有资源 | 不覆盖整份 OBS 集合、不把旧 UUID 改回来、不自动批准恢复结果 |

三条路径是不同操作，不得把“继续登记”显示成“恢复画面”。客户的精确交付备份恢复入口独立于本页；客户不能进入此调试人员修复流程。

## 2. 共同入口和恢复票据

连接和扫描只读。先读取当前 OBS 的安装、上下文、源和滤镜完整身份，以及输入解释、live_revision、state_hash；再读取历史证据并分类。缺少字段就标记未知，不能用名称、路径、设备指纹或 UI 缓存补成精确匹配。

一次人工决策绑定一份恢复票据，包含决策 ID、明确动作、目标机位/绑定、当前完整身份、输入解释摘要、读取到的 revision/hash、证据摘要与本次连接标识。票据不是持久身份；重连、切换集合、变更源/滤镜或发现实时状态变化后必须作废并重新对账。PID 或磁盘路径单独不能授权写入。

角色校验必须在执行端完成，不能相信请求自带的 technician 字符串。现有探针未实现生产认证、完整身份元组或 revision；相关执行守卫因此仍未满足，不能进入正式 ready。

## 3. 状态模型

恢复流程与绑定状态是两个维度。以下状态仅属于恢复流程，不增加或重排已冻结的绑定状态枚举。

| 恢复状态 | 入口或事件 | 允许行为 | 转移 |
|---|---|---|---|
| awaiting_review | 中断重连或发现分歧 | 只读对账、展示可选操作；普通参数写入关闭 | 人工选择后进入 preparing |
| preparing | 明确选择动作和目标 | 重新校验票据、权限、身份与证据；创建并回读安全记录 | 准备完整进入 applying；失败进入 blocked |
| applying | 执行前全部守卫成立 | 仅执行选定的恢复动作，不能夹带普通调色命令 | 确认结果后进入 awaiting_reconfirmation；结果未知进入 outcome_unknown |
| awaiting_reconfirmation | 决策与结果已持久记录 | 复核新绑定及输入、创建新工作确认点；仍禁止普通参数写入 | 全部重新确认后进入 resolved |
| resolved | 精确身份、输入、当前状态和持久记录均再次通过 | 恢复门禁可释放；普通写入仍受绑定和 revision 门禁约束 | 任何新分歧回 awaiting_review |
| blocked | 准备失败、权限不足或证据不能使用 | 保留 OBS 现状及原证据，展示原因，可重新只读对账 | 重新评估后回 awaiting_review |
| outcome_unknown | 发送后断线、超时或结果不能确定 | 禁止重放/自动补偿；按决策 ID 查询并读取 OBS 实际状态 | 明确结果后重新对账 |

恢复门禁从入口一直保持到 resolved。即使绑定缓存被错误设置成 ready，也不能绕过门禁。resolved 不等于批准确认点，不等于客户可恢复的交付结果。

若 OBS 已接受修改但本地记录失败，按既有契约进入 recovery_degraded：保留 OBS 当前结果、阻止继续写入，不能自动回滚。它不能被当作普通的“未执行失败”重试。

## 4. 每条路径的执行规则

### 采用当前状态：优先实现的第一条路径

1. 技师明确选择以当前状态继续，重新读取有效产品状态，保留旧损坏/中断证据。
2. 不需要旧日志完整；必须能完整读取当前状态，并持久保存一个新的工作确认点及决策记录。任一步失败，不放行后续写入。
3. 不调用产品参数更新，不修改上下文 ID，不重放旧撤销历史。记录只引用当前身份及实际读出的状态。
4. 若当前身份歧义或输入解释未知，可以保留只读诊断，但不能以“采用当前”绕过冲突；需另行显式重绑/确认。
5. 完成后进入 awaiting_reconfirmation。新工作确认点不升级为批准确认点。

### 继续登记：仅补完已知同一事务

仅适用于 registration_pending_collection 或 registration_saved_unconfirmed，且原登记记录、检查点完整性及旧/新上下文关系均有效。执行前还须确认当前选中的集合仍是该事务目标，拟登记新 ID 未被其他已知集合占用；目录外副本未知性继续保留。

- 当前仍为旧 ID：按原事务的同一个新 ID 继续，不再随机产生第三个 ID；保护当前状态，提交元数据并回读实际落盘结果。
- 当前已为新 ID：只对账确认已完成步骤，不重复保存或修改像素参数。
- 记录缺失/损坏、检查点不完整、身份分歧或新 ID 冲突：拒绝继续。checkpoint_only_no_registration 不是可继续的已知事务；如需重新登记，另开显式流程和新变更前保护记录。

所有原证据保留，以追加的新决策记录说明取代关系，不直接改写历史证据。成功后仍为 bound_unconfirmed，不继承旧输入确认或撤销历史。

### 回滚确认点：正式恢复前仍有工程依赖

必须为当前产品滤镜可使用的确认点，完整身份精确一致、输入语义相容、算法和资源版本支持、内容摘要有效，且已明确展示目标差异并由技师确认。

先保存并验证当前状态的恢复点，再以 command_id、expected revision 和完整身份提交原子恢复。执行端在接受前重新校验；若目标变化必须整体拒绝。成功后读取确认 revision/hash，创建新的工作确认点并记录结果。响应丢失进入 outcome_unknown，查询同一决策，不自动重复恢复。

现有实验的整份集合 checkpoint.json 仅是中断证据，**不是本路径的可应用确认点**，不得整体复制回场景文件或恢复其旧 context ID。若要撤销身份登记，必须另行设计；不能伪装成调色回滚。恢复失败不应自动尝试另一条路径。

## 5. 现有八类诊断如何进入选择

| 诊断 | 采用当前状态 | 继续登记 | 回滚确认点 |
|---|---|---|---|
| checkpoint_only_no_registration | 当前状态可完整读取时可准备 | 不允许；缺事务 | 另有独立有效产品确认点才可准备 |
| registration_pending_collection | 同左；旧登记须明确标记不再继续 | 完整核对后可准备 | 同上，不回滚登记元数据 |
| registration_saved_unconfirmed | 当前身份重新确认后可准备 | 可只读对账已有步骤 | 同上 |
| registration_corrupt | 不依赖损坏旧记录，但保留原证据 | 拒绝 | 同上，不信任损坏记录引用 |
| checkpoint_missing_or_invalid | 当前有效状态可读取时可准备 | 拒绝 | 不能用失效检查点，需独立有效确认点 |
| checkpoint_integrity_mismatch | 同上 | 拒绝 | 同上 |
| registration_incomplete_or_mismatched | 同上且身份分歧须先处理 | 拒绝 | 独立完整身份与确认点另行判断 |
| identity_divergence | 必须复核当前对象并显式重绑；不自动采用旧关系 | 拒绝 | 不能跨身份套用旧确认点 |

“可准备”不是“可执行”或“可写”。三条路径都受共同权限与实时身份守卫约束。

## 6. 验收与执行顺序

验收清单：[p4-manual-recovery-acceptance.csv](../review/p4-manual-recovery-acceptance.csv)。全部标记 planned；没有运行时通过项。

第一轮仅实现隔离探针的“采用当前状态”路径：建立新工作确认点，检查旧证据不变和 OBS settings 零写入，重启后仍未确认。待两端证据成立再实现继续登记。回滚必须等待产品状态快照和 revision/原子事务能力，不能用整集合复制提前冒充实现。

原型的空场景测试字段可以验证流程结构，但完整产品身份、认证、画面保持、并发与原子性需各自真实证据；不会用模拟 role 或静态表通过代替生产验证。P4 仍未通过。

本轮仅设计与契约一致性核对，无 DLL 变更、构建部署或 OBS 操作，未提交、未推送。既有冻结契约未修改。

## 7. 本轮验证证据

可粘贴的既有规划契约验收命令：

```powershell
python -B tools/verify_p3_gate_review.py
python -B tools/verify_checkpoint_undo_recovery_contract.py
python -B tools/verify_session_source_binding_contract.py
```

实际输出原文：

```text
p3_cross_contract: contracts=4, shared_invariants=12, passed
end_to_end_chain: stages=10, identity_checkpoint_restore_migration=consistent
audit_findings: resolved=4, contract_blockers=0
gate_criteria: passed=8, p4_validation_dependencies=5
owner_decision=approved
p3_gate_status=passed_planning_only_v0_frozen
checkpoint_contract: principles=9, artifacts=6, passed
transaction_contract: revision_guards=4, gesture_coalescing=passed, undo_redo=passed
recovery_state_machine: states=7, transitions=14, no_auto_replay=passed
retention_privacy: protected_checkpoints=passed, forbidden_fields=4
acceptance_scenarios=14
contract_status=planning_verified_runtime_not_implemented
binding_contract: identifiers=7, identity_tuples=3, entities=6, passed
binding_state_machine: states=7, transitions=12, conflicts=7, passed
restore_matching: exact_customer=true, guided_technician=true, mismatch_no_mutation=true
acceptance_scenarios=12
contract_status=planning_verified_runtime_not_implemented
```

新 CSV 的结构检查命令：

```powershell
@'
import csv
from pathlib import Path
rows=list(csv.DictReader(Path('review/p4-manual-recovery-acceptance.csv').open(encoding='utf-8',newline='')))
assert len(rows)==22 and len({r['id'] for r in rows})==22
assert {r['status'] for r in rows}=={'planned'}
assert {r['path'] for r in rows}=={'shared','adopt','continue','rollback'}
assert all(all(r.values()) and None not in r for r in rows)
print('manual_recovery_acceptance: cases=22, unique_ids=22, paths=4, runtime_passed=0, all_planned=True')
'@ | python -B -
```

实际输出原文：

```text
manual_recovery_acceptance: cases=22, unique_ids=22, paths=4, runtime_passed=0, all_planned=True
```

这些检查没有执行 CSV 场景，没有验证新状态机运行行为或原子性，也不将新的工程设计自动升级为冻结契约。
