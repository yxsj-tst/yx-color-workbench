# P4 命令结果编解码与隔离响应适配器

日期：2026-11-29。P4 整体仍未通过；本轮不提交、不安装客户 OBS。

## 已完成范围

`tools/command_result_codec.py` 实现恢复场景的严格响应编解码和客户端门禁。`tools/prototype_command_result.inc` 在真实隔离探针的命令回调中产生 JSONL 响应，不是把旧日志转换成结果。测试传输采用私有响应文件，尚无正式 IPC、鉴权、通用请求解析器或任意命令路由。

请求接纳、执行和保存确认分别表达。实际接受但记录失败的命令可返回 `outcome=unknown`、`execution_status=accepted`，保留已知 revision/hash；缺少回执不等于从未执行。身份错误的查询返回请求拒绝、命令结果未知，不泄露目标结果或当前观察。

客户端核对 request_id、command_id、完整身份四元组和预期请求摘要。每个客户端请求使用独立 request_id；同一提交的 accepted 和最终通知共用该 ID，后续查询另用新 ID。结果与当前观察分别保存，解析失败会使观察失效。当前恢复配置只允许 `write_gate=blocked`，committed 不会自动授予写权限，草案中的 ready 尚未实现。

## 验证结果

9 组单元测试覆盖 7 个草案例子的往返、27 种非法字段变体、10 种畸形 JSON，以及相关性校验、空观察、历史结果与当前观察分离。拒绝重复键、非有限数值、错误类型/身份/摘要、冲突状态、截断、非法 UTF-8、多文档和超限输入。64 KiB 是实验配置上限，不是产品性能承诺。

OBS 30.0.0 与 33.0.3 各完成 9 类保存确认故障和 2 类跨身份查询，共 22 个实际场景、82 条结构化响应。每端 41 条均通过严格解析、相关性核对和编解码往返；查询没有更新参数，客户端始终禁止写入。两端加载同一 DLL：

`64c5efc3d9ece9ec6d88d3213b48baa44a51117e8bf0127b8cd6a27c2b886449`

私有证据位于 `review/runtime-private/persistence-{30,33}-wire1-*` 及 `persistence-{30,33}-wireMismatch{installation,filter}-success`；每次运行的 result.json 记录响应文件摘要。私有目录由 Git 忽略。结束时进程查询记录为 OBS 数量 0；本轮只启动隔离 portable 实例，没有启动或关闭客户 OBS。

## 可复验命令与输出

在仓库根目录运行：

```powershell
python -B tools/test_command_result_codec.py
python -B tools/verify_command_result_wire_evidence.py
python -B tools/verify_persistence_confirm_evidence.py --run wire1 --full-identity
python -B tools/verify_command_result_design.py
git diff --check
```

自测输出原文（单元测试省略逐项名称）：

```text
Ran 9 tests in 0.007s

OK
negative_response_variants=27
command_result_wire: obs=30, live_cases=11, structured_messages=41, strict_roundtrip=passed, client_gate=blocked, query_updates=0
command_result_wire: obs=33, live_cases=11, structured_messages=41, strict_roundtrip=passed, client_gate=blocked, query_updates=0
same_dll_sha256=64c5efc3d9ece9ec6d88d3213b48baa44a51117e8bf0127b8cd6a27c2b886449
transport=isolated_response_files; general_request_parser_ipc_auth_and_historical_commit_producer=not_implemented
persistence_evidence: obs=30, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
persistence_evidence: obs=33, cases=9/9, checks=235/235, query_updates=0, no_false_committed=True
same_dll_sha256=64c5efc3d9ece9ec6d88d3213b48baa44a51117e8bf0127b8cd6a27c2b886449
confirmation_scope=OBS_file_and_receipt_readback_plus_completion_record; power_loss_durability=unverified
identity_scope=installation/context/source/filter; state_container=SDK_filter_settings
command_result_draft: binding_fields=4, mapped_labels=10/10, example_cases=7/7, cross_field_rules=passed
acceptance_plan: cases=18, runtime_passed=0, all_planned=True
evidence_label_coverage=verified; formal_request_endpoint_and_full_acceptance=not_implemented
```

构建使用 `./tools/build_frontend_probe.ps1`，已将本轮 DLL 部署至两个隔离宿主。需要重新运行实际故障矩阵时：

```powershell
foreach ($v in @('30','33')) {
    python -B tools/run_persistence_confirm_probe.py --version $v --run wire1 --case all --full-identity --emit-results
    if ($LASTEXITCODE -ne 0) { throw 'matrix failed' }
    foreach ($m in @('installation','filter')) {
        python -B tools/run_persistence_confirm_probe.py --version $v --run ('wireMismatch'+$m) --case success --full-identity --emit-results --identity-query-mismatch $m
        if ($LASTEXITCODE -ne 0) { throw 'identity query failed' }
    }
}
```

## 尚未证明的内容与下一步

实际生产端仍是固定 restore1 和 scratch 参数；输入语义摘要来自 scratch 声明，不代表真实相机信号验证。通用 action、浮点规范化和资源摘要尚未实现。历史 committed revision 3 与当前观察 revision 4 的分离只通过编解码合成向量测试，实际 C 端尚无这一历史完成记录生产能力。

草案 18 项正式入口验收仍全部 planned；上述运行证明响应适配器的子集，不能将其计为完整入口验收。冻结契约未改。并发、生产权限、安装生命周期、断电耐久性与真实调色仍未验证。

下一步实现严格请求对象解析和隔离通用分发入口，由服务端计算语义摘要并执行接纳检查，再逐项核对正式验收；正式 IPC 与鉴权随后单独推进。

## 2026-11-29 更新：请求入口切片

已完成严格整数实验请求解析与内存分发，见[下一轮记录](50-p4-strict-request-admission-dispatch.md)。尚未连接 OBS 执行侧，不改变本文的实际 C 端能力边界或正式验收状态。
