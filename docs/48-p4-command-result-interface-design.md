# 2026-11-29：统一命令结果接口设计

状态：版本化工程草案，尚未接入命令端或 IPC；不更改已冻结规划契约。机器模型为 [command-result-v0-draft.json](../review/command-result-v0-draft.json)，运行验收表为 [p4-command-result-acceptance.csv](../review/p4-command-result-acceptance.csv)，18 项均为 planned。

## 1. 两层结果、两个状态轴

先区分本次请求是否被接纳，与所查询命令的执行结果。查询因为身份错误被拒绝，并不能说明原命令被拒绝；只能报告 request_status=rejected、command outcome=unknown。

命令结果再分执行和保存两个轴，顶层 outcome 只作摘要：

| outcome | execution_status | persistence_status | 含义 |
|---|---|---|---|
| accepted | accepted | pending | 已知运行时接受，仍等保存确认 |
| committed | accepted | confirmed | 已知接受且具有指定作用域的保存完成证据 |
| rejected | rejected | not_applicable | 本次提交在修改前被明确拒绝 |
| unknown | accepted 或 unknown | unknown | 结果未完整确认；保留已知执行事实 |

accepted 不是持久成功。unknown 也不是“肯定未执行”。提交成功但完成记录失败时，必须保留 execution_status=accepted 和已知 result，不能只回一个“失败”让客户端重发。

当前已验证 persistence_scope 仅为 process_restart_readback，不能表达或推导断电耐久性。未确认的 scope 为 none。committed 不等于批准画面、不等于交付备份、不自动解除写入门禁。

## 2. 请求与身份

请求 schema 为本项目的新 v0-draft，操作先限定 submit / query。它不是旧项目协议版本号。

共同必填：request_id（每条消息独立）、command_id（同一意图重试保持）、完整 requested_binding 四元组。提交另含显式 input_semantics_hash、expected_revision、动作及全部语义 payload/兼容声明；恢复动作必须引用已校验确认点摘要和前置恢复点。

规范请求摘要覆盖动作、完整身份、输入解释、兼容声明、base revision 和全部语义 payload；排除传输 request_id、显示名称、时间及是否重试等非语义字段。服务端重算，不信任客户端声称的摘要。具体严格编码/浮点规范需在参数 schema 和实现时固定，本草案不拿测试整数串冒充最终格式。

query 携带完整身份、command_id 与 expected_request_hash，仅读取已有结果。不同消息 request_id 不改变原 command_id。同 ID 不同语义拒绝，不覆盖原回执；查询找不到回执也不能自动生成、重放或批准命令。

角色、权限、安装锚点和文件系统路径不接受请求体自行授予。身份路径由受信执行端定位，权限来自另行认证会话；本轮未实现该机制。显示名称、PID 或路径不能代替四元组。源/滤镜/输入改变后不沿用旧写权限。

## 3. 响应字段

响应包含 schema、operation、request_id、command_id、requested_binding、request_status、outcome、两个状态轴、persistence_scope、reason、已核验 request_hash、result、observed 和 write_gate。

- requested_binding 只回显请求，不能当作已核实目标。
- result 是该命令被接受时的原 result_revision / state_hash，不因后续编辑而改写。未知则 null，不填 0 或 UI 缓存。
- observed 是本次实际读取的目标身份、当前 revision/hash、输入摘要和 observation_id。它是时点观察，不保证客户端收到响应时仍最新；无法授权/读取时为 null。
- query 身份错误时不返回另一目标的实时状态或回执。reason 使用版本化机器码，面向人的文案由界面另行表达。
- request_hash 仅在执行端完成授权范围与语义核验后返回，否则为 null；不能把客户端自带的摘要回显成“已验证回执”。
- write_gate 是独立的执行端观察，不由 outcome 自动计算。原型恢复路径始终 blocked；未来 ready 仍须身份/输入/权限/恢复/并发全部守卫成立，新命令照常在执行端重验。

历史命令 result_revision=3、当前 observed_revision=4 是合法组合：原命令成功后已有新编辑，不得让界面用旧回执覆盖当前预览状态或把参数“回退到 3”。只有仍有效且未被损坏的原持久完成证据，才可将历史 outcome 保留为 committed；当前原型只验证了历史运行时回执，没有实现此类历史持久完成查询。

## 4. 当前探针映射

机器模型列出 10 个已存在状态标签的候选映射，包括 accepted_pending_persistence、committed_unconfirmed、completion_record_failed、persistence_unknown、saved_no_completion_record、pre_state_no_durable_ack、identity_mismatch，以及三个分歧/坏证据标签。

不能机械按字符串升级证据：对于 restore_incomplete_or_divergent 或 invalid_completion_record，保守返回 unknown；只有独立验证出接受回执时，才可保留 execution_status=accepted。对于 saved_no_completion_record，当前探针已核对执行回执与状态，但缺少保存完成记录，所以执行已知、保存确认仍未知。

现有 C 原型的数字返回值 1/2 和 tx_ack_revision 仍是内部运行时结果。不能直接序列化成 committed。也不能把查询过程中的 request rejected 错当作原提交 outcome=rejected。

## 5. 客户端处理

发送修改后，等待确认期间不自动追加下一笔依赖写入。accepted 可展示已知实时结果，但不能显示“已保存完成”；unknown 必须展示已知执行事实、保留当前画面并进入对账，不能自动重发、回滚或把滑块复位。

响应丢失后查询同一 command_id 和摘要，不生成新 ID 伪装成重试。即使 query 得到 committed，仍要依据当前观察与独立门禁决定能否继续；结果不自动批准调色或生成客户备份。

未知 schema、缺字段、矛盾状态轴、非法 revision/hash 都按协议错误处理，保持禁止写入；不能向下猜测成功。请求被拒绝只说明本请求未获授权或接纳，不保证其他 OBS 操作从未改变画面。

## 6. 本轮交付与下一步

本轮只完成设计、候选状态映射、7 个含历史/未知/拒绝边界的示例和 18 项待运行验收。已有故障证据用于核对标签覆盖，不将其当作新接口已实现。冻结契约不改，P4 仍未通过。

下一轮先在隔离原型增加结果对象与严格序列化/解析，覆盖 known accepted + unknown persistence、查询拒绝、历史回执和字段矛盾；随后再连接正式命令入口。完整安装生命周期、认证、并发和断电耐久性继续留作独立验证。

无 DLL 变更、构建部署或 OBS 操作；未提交、未推送。

## 7. 验收命令与输出原文

```powershell
python -B tools/verify_command_result_design.py
python -B tools/verify_p3_gate_review.py
python -B tools/verify_checkpoint_undo_recovery_contract.py
```

设计检查输出：

```text
command_result_draft: binding_fields=4, mapped_labels=10/10, example_cases=7/7, cross_field_rules=passed
acceptance_plan: cases=18, runtime_passed=0, all_planned=True
evidence_label_coverage=verified; response_serialization_and_command_entry_integration=not_implemented
```

冻结规划契约检查输出：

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
```

owner_decision=approved 是既有 P3 的历史批准字段，不是本次接口草案已被用户批准。设计检查只核对状态轴、字段清单、示例投影和既有标签覆盖，不执行 18 个新验收场景，也不验证完整 wire schema、序列化或网络行为。

## 2026-11-29 更新：响应实现进展

后续已实现严格恢复响应编解码和隔离回调文件适配器，见[实现记录](49-p4-command-result-codec-and-adapter.md)。上文输出保留为设计阶段历史证据；草案元数据现标为 draft_response_codec_and_isolated_adapter_implemented。当前恢复配置只支持 blocked，不实现 ready；历史结果与较新观察分离有合成测试，实际历史完成记录生产端尚未实现。18 项正式请求入口验收仍 planned，不以响应子集测试替代完整验收。
