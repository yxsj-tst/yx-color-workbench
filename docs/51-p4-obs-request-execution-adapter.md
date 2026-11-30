# P4 严格请求接入隔离 OBS 执行侧

日期：2026-11-29。本轮接通请求解析 → 执行侧复核 → 真实 SDK 测试滤镜整数状态 → 响应 → 客户端校验。P4 整体仍未通过。

## 改动和边界

`obs_request_adapter.py` 先严格解析整个实验请求批次，再生成由可信测试会话固定 SHA256 的文件信封。不接受请求提供角色、文件路径或权限。`prototype_request_dispatch.inc` 在 OBS UI 线程读取同一份字节、核对固定摘要，再解析信封；这不是面对任意调用方的 C JSON 入口。C 端不单独替代 Python 的重复键/类型白名单检查。环境变量和信封是可信本机测试管道，不是生产鉴权或正式 IPC。

执行前重新读取安装锚点、上下文、源 UUID、真实滤镜实例和实际产品状态，检查上下文唯一性、输入解释、兼容声明、base revision。Python 与 C 分别计算同一整数语义摘要，必须一致才进入执行。读取/写入许可由测试会话提供，默认拒绝，不来自请求。

既有事务核心增加内部可选语义摘要参数，旧入口仍使用旧摘要算法；新入口把新摘要和结果写入同一滤镜 settings 回执，参数与回执一起更新。相同 scoped command_id/摘要返回原结果，不重放；不同摘要不覆盖回执。查询比对 expected_request_hash，不匹配时不返回目标结果、观察或摘要。缺少回执只能 unknown。原 existing-history 回执保留。

所有新入口成功响应仍为 accepted/pending，不输出 committed；重启后读到回执也不自动升级为保存完成。历史 accepted 结果 revision 3 与当前观察 revision 4 已在真实滤镜中分开返回，不把这项证据称为历史 committed 完成记录。

仅 set_scratch、整数 a/b、passthrough 测试滤镜，无真实调色、恢复动作、资源授权、正式会话鉴权或并发控制端。身份/输入变化测试是修改未运行的隔离 fixture 后再次启动，不证明执行中外部修改或 GPU/OBS 多线程竞态安全。

## 实际双端验证

OBS 30.0.0 和 33.0.3 各 8 阶段、35 条响应、2 次新命令更新；总计 16 阶段、70 条响应、4 次实验参数更新。

| 阶段 | 每端响应 | 每端参数更新 | 验证内容 |
|---|---:|---:|---|
| warmup | 1 | 0 | 无回执查询，OBS 自动补齐滤镜元数据 |
| apply | 21 | 2 | 新提交、重复、冲突、stale base、错误输入/兼容、四个身份错误、查询摘要错误、历史结果分离 |
| query | 5 | 0 | 重启后查询；只读会话拒绝提交 |
| retry | 2 | 0 | 重启后同意图回执重用 |
| denied | 2 | 0 | 无会话读写许可，不泄露目标信息 |
| tamper | 0 | 0 | 信封固定摘要不匹配，批次执行前拒绝 |
| rebound | 2 | 0 | 实际滤镜实例已变，拒绝旧身份 |
| inputchanged | 2 | 0 | 实际输入解释已变，拒绝旧请求 |

首次 entry1 运行的功能响应通过，但源完整比较被 OBS 首次保存补齐的默认滤镜字段触发；没有修改产品执行判据。entry2 增加独立只读预热，逐一核对原滤镜字段和所有已有源字段未改，再使用完整规范化结果作基线。后续零更新阶段比较完整 sources，更新阶段只排除目标滤镜的产品状态后比较完整 sources。原场景文件及安装锚点/身份请求的摘要均核对不变。

16 组请求测试与 9 组响应测试通过。旧显式恢复/保存确认入口在同一新 DLL 下两端各跑一个 success 场景，各 31 检查通过、查询零更新；这是旧入口兼容回归，不表示本轮新请求入口已完成保存确认。

实际加载 DLL SHA256：

`b675796df5bfb4dffc26979e46f450bc4892ea1a32085bb1630cf6bf5cf1e318`

## 命令与自测输出

在新仓库根目录执行，entry2 和 entryRegression1 是本轮已使用的证据名称；重跑实际宿主应换新名称，脚本拒绝覆盖证据。

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_request_dispatch_probe.py --version 30 --run entry2
python -B tools/run_request_dispatch_probe.py --version 33 --run entry2
python -B tools/verify_request_dispatch_evidence.py --run entry2
python -B tools/test_command_request_dispatch.py
python -B tools/test_command_result_codec.py
python -B tools/run_persistence_confirm_probe.py --version 30 --run entryRegression1 --case success --full-identity --emit-results
python -B tools/run_persistence_confirm_probe.py --version 33 --run entryRegression1 --case success --full-identity --emit-results
```

输出原文（省略单元测试逐项名称及阶段明细）：

```text
request_dispatch_summary: obs=30, phases=8, responses=35, updates=2, query_retry_negative_updates=0
request_dispatch_summary: obs=33, phases=8, responses=35, updates=2, query_retry_negative_updates=0
request_dispatch_evidence: obs=30, phases=8, responses=35, updates=2, historical_revision=3/observed=4, query_retry_negative_updates=0
request_dispatch_evidence: obs=33, phases=8, responses=35, updates=2, historical_revision=3/observed=4, query_retry_negative_updates=0
same_dll_sha256=b675796df5bfb4dffc26979e46f450bc4892ea1a32085bb1630cf6bf5cf1e318
scope=trusted_pinned_file_gateway_and_actual_scratch_filter; ipc_auth_power_loss_and_color=unverified
Ran 16 tests in 0.011s

OK
persistence_case: obs=30, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=30, cases=1, checks=31, query_updates=0
persistence_case: obs=33, case=success, committed_emitted=True, query=committed_unconfirmed, checks=31, query_updates=0
persistence_summary: obs=33, cases=1, checks=31, query_updates=0
Ran 9 tests in 0.007s

OK
negative_response_variants=27
```

证据目录为私有忽略路径 `review/runtime-private/dispatch-{30,33}-entry2/`、`persistence-{30,33}-entryRegression1-success/`。包含批次、响应、日志、场景快照及摘要，离线校验器重算请求摘要并验证客户端关联和响应状态；不把文件摘要当成对恶意本机管理员的安全保证。

结束进程查询 `review/runtime-private/entry2-final-processes.json` 记录 OBS 数量为 0。git diff --check 无输出，但当前仓库内容未跟踪，该命令不覆盖未跟踪文件；新增 C 已实际构建并在两端加载，新增 Python 已运行。

## 当前进度与下一步

18 项正式入口验收仍 planned。CR03/04/08/09/18 的行为已有上述隔离入口证据；CR07 只证明历史 accepted 与当前观察分离，不能签为历史 committed；CR15 严格拒绝权限/路径有 Python 入口测试。其余保存完成、恢复资源、生产鉴权、安装生命周期、运行中变化和断电边界仍需单独完成。

下一步为恢复命令建立服务端资源注册与保护点接纳：请求只引用已验证资源标识和摘要，执行端负责路径与保护点，复用既有显式恢复门禁；再将新语义摘要贯穿保存确认及中断对账。之后再推进正式 IPC。冻结契约未改、未提交、未操作客户 OBS；本轮只构建并部署至私有 portable 测试宿主。

## 2026-11-30 更新：资源恢复入口

实验资源目录与恢复接纳已实现，见[资源注册证据](52-p4-restore-resource-admission.md)。仅进程内可信目录和隔离测试会话，不代表生产资源授权；新入口仍不报告 committed，保存确认和重连对账尚未接入。
