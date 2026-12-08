# P7-UI-S9-STABILITY-BUNDLE-01 QA

- 版本commit/产物hash、环境：`c40e6af4721b19ff65839c1fb2547f6c162eed76`；Windows NT 10.0.26300.0；Python 3.12.10；隔离 portable OBS 30.0.0；obs-websocket 5.3.3。
- 执行者/独立性：独立QA新上下文；专用干净worktree，未使用主工作树的未提交 `product/yx_cwb_s2/apply.py`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | v0–v16中性；workflow product成员；运行时成功/失败关闭 | 17个schema均中性/非空间/可LUT；product job与needs存在；success通过，failure/skip/cancel/empty拒绝 | pass |
| AC-02 | v0注入升级v16并保留revision；非法历史状态拒绝 | revision 77保持；未知schema和启用v0占位LUT均抛 `ProtocolError` | pass |
| AC-03 | 状态隔离；全局/空间/禁用/惰性/窗口关；恒等/禁用/零mix/并行支路 | 黑盒断言全部通过；活动空间状态实际烘焙抛 `ValueError` | pass |
| AC-04 | v0边界保持来源schema语义 | `[1,1,1]` 升级执行差异 `0.050000000000000044`；v0直接与LUT采样差异 `0.0` | pass |
| AC-05 | 精确tip全量、portable、windows、diff卫生；授权隔离OBS/GPU扩展 | 产品618 OK（skip 2）；portable/CI 34 OK；Windows 149 OK；diff check通过；OBS/GPU 65³ LUT max 3.0、mean 0.2841493，阈值3/0.5 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖正常与拒绝路径、历史schema、空间能力、并行有效支路、LUT兼容和CI失败关闭。隔离OBS运行前无 `obs64.exe`；运行后进程退出，`global.ini`、WebSocket禁用和认证恢复。未写客户数据。
- 未测及原因/缺陷关联：GitHub hosted CI需远端PR；客户安装无任务专用隔离目标/回滚验收路径；采集设备、真实相机链路、4K60、HDR显示not_run。未发现QA缺陷。
- 当前结论与允许推进范围：独立QA pass，open findings=0；允许进入远端PR/hosted CI准入，不代表产品Gate、客户安装或发布通过。
- 负责人验收/部署授权另行记录：未授权推送、合并、发布或客户安装。

私有原始证据：`review/runtime-private/independent-qa-c40e6af/`；原始JSON SHA-256 `BA97BA824847D01A630C17CCB020F68EA693F0FF9F832117709ED1835B11DEC6`，LUT `20D4AC31197C477CA922156A8E003A1B3885B1B54C753F30211F54B6F0F3DA2F`，截图 `F6335DB7ADBD925C7DE91715EC53B2DC72D02F6598A998A330907C528F235067`。

## Closeout 增量QA

- 版本：`27ea3b68b3fcd6256f571fbee27f88df8c8049c9`；范围 `c40e6af..27ea3b68`；独立只读QA，开始与结束工作树均干净。
- 代码路径：旧tip中 `_graph_order` 仅有定义、无调用；新tip无该符号。独立AST比较确认删除该函数后其余36个函数逐项相同。
- 文档一致性：7份 `P7-UI-S9*.md` 中无伪换行、`ready_to_try` 或遗留review/QA pending；历史卡为 `superseded`，权威卡状态唯一；AC-01～AC-63无缺失或重复。
- 针对性回归：`apply/graph/v16/GradePlan` 共60项通过；增量diff卫生通过。
- 结论：PASS，新增缺陷0。未重复运行OBS/GPU或硬件；既有隔离OBS/GPU结论仍绑定 `c40e6af`，GitHub hosted、客户OBS、安装、采集设备、真实相机、4K60与HDR显示仍not_run。本结论不授权推送、合并、发布或安装。
