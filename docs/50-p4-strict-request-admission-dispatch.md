# P4 严格请求解析与隔离接纳分发

日期：2026-11-29。本轮完成无 OBS 副作用的请求入口切片；P4 整体未通过。

## 实现

- `tools/command_request_codec.py`：严格 UTF-8 JSON 解析、字段白名单、类型/范围校验及服务端语义摘要。
- `tools/isolated_command_server.py`：串行化接纳检查、整数 scratch 状态执行、内存回执、只读查询，输出上一轮的严格响应格式。
- `tools/test_command_request_dispatch.py`：请求到服务端再到客户端门禁的验证。

实验 schema 为 `yx-color-workbench.scratch-command-request.v0-draft`，不是冻结产品契约。共同字段为 schema、operation、request_id、command_id、requested_binding。submit 另含 input_semantics_hash、compatibility、expected_revision、action、payload；query 只增加 expected_request_hash。只有 set_scratch 动作，a/b 必须是 0..100 的整数；不接受 bool、float、恢复动作、文件路径、角色或请求携带的写权限。恢复动作必须另行接入已校验资源和前置恢复点，不能拿 set_scratch 绕过恢复流程。

服务端摘要采用显式实验 schema 域分隔和排序紧凑 JSON，覆盖完整绑定、输入解释摘要、兼容声明、base revision、动作及完整 payload；排除 request_id、command_id。command_id 在绑定的服务实例内定位回执，摘要定位其语义。此格式只支持整数，不代替未来浮点参数、资源摘要或现有 C 探针的摘要格式。

读取/写入权限由调用侧可信会话参数提供，默认均为 false，且要求真正的 bool。此参数只是实验依赖注入，不是生产鉴权。先检查读取权限与四元组，再读取回执；新提交再检查写权限、输入解释、兼容版本和 expected_revision。请求解析失败抛出 ProtocolError，不构造伪造的命令结果，不访问目标状态。

相同 scoped command_id + 相同语义返回原回执，忽略因原执行而变旧的 base，不重复执行；不同语义拒绝并保留旧回执。query 从不创建回执或改参数；预期摘要错误时不返回结果、观察或摘要。无回执返回 unknown，不推断未执行。内存中重建服务后，即使当前参数恰好等于目标，也不推断原命令成功。

成功仅返回 accepted/pending，永不产生 committed；历史 accepted 结果 revision 3 与当前观察 revision 4 分别表达。所有响应 write_gate 仍为 blocked。可信实验会话许可与恢复界面的 blocked 是不同层：本模块不提供恢复放行逻辑，也不连接 OBS。

## 验证

15 组请求/分发测试通过：严格字段和畸形 JSON、权限与四个身份字段、输入/兼容/base 检查、服务端摘要覆盖、客户端相关性、相同意图重试、同 ID 冲突、查询隐私、历史结果分离、revision 溢出、内存回执丢失，以及两种进程内并发。

并发测试分别提交 12 个同 base 的不同命令、12 个同意图重复命令。前者只一个接受，后者都获得同一结果，两者均只执行一次。锁只覆盖本进程的 scratch 服务；不证明 OBS 主线程、其他控制端或外部编辑的并发安全。服务实例绑定与输入解释固定，运行期间切换目标/输入的接入检查尚未实现。

在仓库根目录复验：

```powershell
python -B tools/test_command_request_dispatch.py
python -B tools/test_command_result_codec.py
git diff --check
```

自测输出原文（省略逐项名称）：

```text
Ran 15 tests in 0.012s

OK
Ran 9 tests in 0.008s

OK
negative_response_variants=27
```

git diff --check 无输出。仓库文件当前整体未跟踪，该命令不涵盖未跟踪文件；本轮三个新增 Python 文件已由上述测试实际导入执行。

## 交付边界及下一步

本轮只修改 Python 和文档，没有修改 C/DLL，因此没有重新构建或部署插件，也没有启动、关闭或写入客户 OBS。上一轮 82 条 OBS 实际响应是历史证据，本轮没有重跑或将其冒充请求入口验收。内存服务不持久化，未实现 IPC、鉴权、安装生命周期、断电耐久性或正式恢复命令；18 项正式验收清单保持 planned。

下一步将严格请求入口接到隔离 OBS 的 scratch 执行适配器：由执行侧重新读取实际绑定、输入解释、revision，在写入前复核；统一请求摘要和回执，验证一次执行与查询零写入。固定实验整数参数，不接真实调色和客户 OBS；恢复命令的资源/保护点门禁随后单独验证。

## 2026-11-29 更新：执行侧接通

后续已接通可信文件网关和实际隔离 OBS 滤镜，两端各 35 响应通过；详见[执行适配器](51-p4-obs-request-execution-adapter.md)。本页保留内存切片阶段的历史结果，不代表新增正式 IPC 或鉴权。请求测试增加网关整批拒绝检查，当前为 16 组。
