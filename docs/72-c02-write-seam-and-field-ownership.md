# C02 第一张卡：写入口接缝与字段归属

2026-11-30。工程设计与 S1 切片范围，不修改冻结契约，不是正式传输协议。S1 运行结果另见 docs/73。

## 审查发现

IsolatedCommandServer 的 scratch 接纳器可以在 session_can_write=true 时更新内存，但响应始终 write_gate=blocked。这是先前实验的刻意限制，不能把该响应字段当成实际拒写守卫，也不能直接当作真实 GPU 写入口。

control_session_lab.ReadonlySession 只接受 hello/bind/observe；握手能力和客户端校验都要求只读、blocked。不能简单加入 submit 或把某一字段切成 ready，就宣称旧只读会话已经支持安全写入。

此前 GPU 夹具从可信票据取得 can_write，并用 OBS 滤镜 UUID 暂代产品实例 ID；完整身份探针则在 settings 里维护独立 p4_filter_instance_id。两者需要明确整合，不能按字段名字相似直接拼接。

另一个命名冲突：只读传输中的 session_id 是每次连接新建的会话；P3 契约 session_id 是可跨重启的调试场次身份。设计中将前者明确称 connection_session_id，后者仍是 service_binding.session_id；不改写冻结字段，也不把重连 UUID 当作持久服务场次。

## 一个 Module，两项 Interface 操作

按 codebase-design 的深模块原则，将复杂守卫集中在 NativeWriteExecutor；其外部 Interface 只呈现：

```text
submit(internal_lease_handle, raw_request_bytes)
query(internal_lease_handle, raw_query_bytes)
```

这个 Interface 包括语义约束，不只是函数名：query 不建立写许可、不补记录；submit 不接受客户端自授予角色、ready 或文件权限；只有执行端实际变更后的证据才能表示已执行；保存完成继续由 C01 确认，不自动解除写门禁。

Seam 放在“已核实的传输上下文进入原生执行 owner”处。internal_lease_handle 由执行端会话登记持有，不能由 JSON 字典构造权限。传输层只能把本连接映射到登记项；显示名、随机 UUID、同用户 SID 或持有本机路径都不等于技师授权。

以下是 Module 内部职责，调用者不应分别调用 validate 再任意调用 apply：

- 原生 transport Adapter 核对实际对端，取得受信会话登记。已有 Win32 只读探针是行为/负例参考，不是原生写端已经实现。
- binding resolver 读取安装锚点、当前集合上下文、真实 source UUID、settings 中产品实例 ID 和唯一性/服务绑定。
- input state 提供已确认解释及代际；未知或变化时保留最后有效状态并停止写入。
- native owner 串行核对 lease/gate/身份/输入/revision，并实施唯一变更；重复命令只返回原回执，不重复变更。
- C01 的 proof/publisher 继续管理已知执行、未知与保存确认，不另造持久化系统。

现有 RecordedObservation 与真实 OBS 观察是可替换的 Adapter 参考；录制值可用于测试读取，不能成为真实写许可的观察来源。当前提出的 Module Interface 尚未作为正式 SDK/类对外发布，S1 只验证内部 native owner 的拒写守卫。

## 字段来源

机器设计：[写入口草案](../review/c02-write-seam-v0-lab.json)；15 项详细来源：[字段表](../review/c02-write-field-sources-v0-lab.csv)。核心约定：

| 字段 | 唯一可接受的来源 |
|---|---|
| peer / connection_session / server_incarnation | 实际传输对端检查及执行端会话登记 |
| service session / camera position / binding | 已确认的持久服务绑定登记，不能用连接 UUID 替代 |
| installation / OBS context | 可信安装锚点、当前真实前端集合及歧义检查 |
| source UUID / filter_instance_id | 实际源 getter / 产品滤镜 settings 的持久 ID |
| role capability / write_gate | 受信 host policy 与原生执行端状态；不取请求体布尔值 |
| input hash / binding generation | 已确认输入解释、当前观察及失效事件代际 |
| revision / execution receipt | 实际原生滤镜状态与执行结果；不是 Python 接纳器计数 |
| completion / approval | C01 保存证据 / 明确画面确认，二者不互相代替 |

ID 初始化与读取分开：新建/登记可生成产品实例 ID，观察缺 ID 时不能悄悄补一个并继续写。复制携带同 ID、多产品滤镜、集合副本/导入必须显式冲突处理，不按名称猜测。

## 首次变更前的检查位置

先严格解析，再核对读身份/作用域；已有同语义命令回执可在只读权限下返回原结果，不意味着执行新写入。新命令则必须在原生首次权威状态变更前同时满足：会话有效、写 capability、执行端 gate 许可、绑定唯一且未失效、输入已确认且未变、兼容性匹配、expected_revision 是当前值。

所有前置检查与首次变更之间不能再跨一个未验证的异步/IPC 步骤。OBS 的 obs_source_update 会合并 settings，并将视频源的 update 回调延迟到视频 tick；因此不能先调用它再把后续回调中的拒绝当成“写前拒绝”。在分线程实现中，需要 owner 调度与代际失效的明确接缝，最终检查必须位于实际变更前。

前端观察不能随意搬到渲染线程；未来如需跨 owner 传递，必须界定强引用、代际、失效和接受结果时点，再用 CR12 在途变更验证。S1 没有证明这一整套竞态处理，不能因单线程夹具通过而关闭 CR12。

## 已选最小切片与后续边界

S1 仅验证 server-owned native gate。默认 blocked 的合法请求必须零 update；受信原生测试夹具显式授予一个受限许可后，正例必须确实执行一次，防止用全拒绝空实现通过。客户端 role/can_write/ready 不能打开守卫。

预先固定 10 项：[S1 执行卡](../review/c02-first-native-guard-acceptance-v0-lab.csv)。本轮实现和运行见 [S1 记录](73-c02-native-write-guard-results.md)。该卡使用单源、单滤镜、明确 SDR 合成输入；CSV planned 是计划/未正式签收状态，不抹掉运行数据。

后续顺序保持小切片：S2 先将真实安装/前端上下文和持久产品实例 ID 接到 GPU binding resolver；S3 再把已核实对端/会话登记接到 native gate；S4 关闭 CR12 真正在途变化与 CR16 真实临时观察不可用。旧只读协议保留，不自动降级到文件票据作为已认证写通道。

S1 的私有 UUID lease 只是登记标识，不是认证密钥；测试夹具授权不等于技师身份授予。完整账号体系仍属后续工程，但 C02 自身最小可信写路径不可省略。预览/性能留在 C03/C04，不在本卡扩展。
