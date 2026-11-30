# P4 控制进程重启后的登记加载与验收缺口

日期：2026-11-30。本轮完成当前 Windows 用户范围的实验登记文件保护及跨控制进程只读加载，并整理 P4 证据矩阵。P4 整体未通过。

## 本轮新增能力

`protected_restore_catalog.py` 将已显式登记的 ticket 路径、摘要、完整绑定、command_id 和请求摘要写入 DPAPI 保护文件。安装 ID 来自可信调用侧，自有目录也由服务侧指定；二者参与用途绑定。文件中仅登记自有目录下的相对 ticket 路径，加载不扫描目录、不自动登记、不从明文文件回退，也不把临时文件认作已提交登记。

使用 Windows 当前用户范围的 CryptProtectData/CryptUnprotectData，只启用 UI_FORBIDDEN，不启用 LOCAL_MACHINE。官方文档说明其通常与用户凭据及本机关联，并提供完整性检测；可选 entropy 在解密时必须一致。此处依此实现安装/目录用途绑定，但没有把 entropy 当成秘密口令。[CryptProtectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)、[CryptUnprotectData](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptunprotectdata)。

初始化和新增登记是显式可信操作，需要测试会话许可；加载/解析没有写权限。新增登记先写入唯一临时文件，flush/fsync、验证保护数据，再替换正式文件。同 scoped command_id 的完全相同登记幂等返回原 ID；不同登记拒绝覆盖。当前仅支持一个可信写入者，不支持并发登记进程。

新控制进程只携带安装 ID、登记根目录及 ticket_id，即可从受保护文件取回 ticket 摘要，并再次核对 ticket 内容、身份和语义摘要；不需要从请求中重新提供可替换的明文 ticket pin。随后复用上一轮只读保存对账，恢复结果始终 write_gate=blocked。信任目录加载不执行恢复命令，也不创建完成记录。

`protected_catalog_worker.py` 是一次性本机测试控制进程，不是正式 CLI/IPC；测试参数来自可信运行器。用户/角色认证尚未实现，不能把该辅助程序的参数视为产品授权边界。

## 实测与限制

9 组单元测试通过，覆盖缺失不初始化、跨实例加载、幂等与冲突、损坏/截断/明文拒绝、安装/目录用途错误、未知或变化的 ticket、替换前中断、合法保护数据但 schema 错误、旧文件回放。上一轮 11 组服务对账测试回归通过。

OBS 30.0.0 和 33.0.3 各完成 14 个独立控制进程用例：初始化、登记、新进程读取、替换前崩溃及再读、替换后崩溃及再读、再次对账、损坏、缺失、错误安装、未知 ticket、ticket 变化、复制到另一目录。每端实际启动一次隔离 OBS 进行新重启查询；14 个控制进程用例复用该观察，不是 14 次 OBS 查询。

两端共 4 次控制进程崩溃，辅助进程以 os._exit(77) 退出，没有终止 OBS 或其他进程。替换前崩溃保留旧登记（generation 1、1 项），替换后崩溃读取完整新登记（generation 2、2 项）。临时文件保留作诊断，加载没有扫描认领。只读加载/对账前后文件清单和摘要一致，OBS 查询零参数更新、零自动重放。

**已测出的限制：旧的合法保护文件可以被回放。** generation 是普通受保护字段，不是外部单调计数器；单元测试确实观察到 generation 2 被旧文件恢复到 1。因此当前没有防回滚能力，不能宣称生产登记安全已完成。只读加载仍保持 blocked。

同一 Windows 用户下恶意程序、跨账号、DACL 加固、密码重置/用户配置迁移、跨机备份、断电耐久性和多写入者尚未验证。当前登记格式不作为客户跨设备恢复包；跨设备需另行授权与绑定设计。

本轮仅改 Python/文档，没有改 C、重建或重新部署 DLL。实际 OBS 使用前轮隔离 passthrough 探针。活动 fixture 的初始化重置由测试运行器明确执行，不是加载服务自动补偿；源参数和其他场景文件核对未被查询修改。未操作客户 OBS，未提交。

## P4 验收收拢

新矩阵：[18 项证据状态](../review/p4-evidence-status-2026-11-30.csv)。每行列出证据层级、来源和剩余工作，正式验收状态仍全部 planned；原验收计划未改。

| P4 范围 | 当前结论 | 主要剩余项 |
|---|---|---|
| 身份与绑定 | OBS 30/33 有隔离证据 | 生产入口、运行中外部变化 |
| revision、幂等、冲突 | 隔离入口有证据 | 正式通信及多控制端并发 |
| 资源恢复与保存对账 | 当前状态有双端证据 | 新完成记录写入失败、完成响应丢失、历史 committed |
| 控制进程登记加载 | 当前用户 DPAPI 实验通过 | 防回滚、权限、生产生命周期、跨用户/跨机 |
| GPU 调色/恒等与性能 | 仅有无调色 passthrough 身份滤镜 | 真正渲染与性能原型 |
| 正式通信与预览 | 未完成 | 协议通道、鉴权、生命周期、预览对齐 |
| 实际相机/采集/输出 | 色彩 reference 与素材板已有 | P2 真实设备和输入链路验证 |

优先补 CR06 的新完成记录写入失败、CR11 的新入口完成响应丢失，两者不能只靠旧探针证据签收；随后再推进正式通信的最小切片。CR07 历史 committed、CR12 真正在途变化、CR16 实际观察暂不可用仍明确保留。

## 可粘贴命令与输出

在新仓库根目录运行。catalog1 是本轮已使用的证据名，重跑实际测试请换名；需要上一轮 recoveryBase1 的成功恢复基线。

```powershell
python -B tools/test_protected_restore_catalog.py
python -B tools/test_restore_recovery_service.py
python -B tools/run_protected_catalog_probe.py --version 30 --run catalog1
python -B tools/run_protected_catalog_probe.py --version 33 --run catalog1
python -B tools/verify_protected_catalog_evidence.py --run catalog1
python -B tools/verify_p4_evidence_status.py
```

自测输出原文（省略逐项名称）：

```text
Ran 9 tests in 0.184s

OK
Ran 11 tests in 0.159s

OK
protected_catalog: obs=30, controller_cases=14, controller_crashes=2, obs_queries=1, query_updates=0, automatic_replay=0, restored_gate=blocked
protected_catalog: obs=33, controller_cases=14, controller_crashes=2, obs_queries=1, query_updates=0, automatic_replay=0, restored_gate=blocked
protected_catalog_evidence: obs=30, controller_cases=14, controller_crashes=2, obs_queries=1, read_only_reload=True, gate=blocked
protected_catalog_evidence: obs=33, controller_cases=14, controller_crashes=2, obs_queries=1, read_only_reload=True, gate=blocked
scope=current_Windows_user_DPAPI_single_writer; rollback_protection=not_implemented; cross_account_acl_power_loss_and_production_auth=unverified
p4_evidence_status: items=18, formal_passes=0, remaining_documented=18, evidence_references=resolved
p4_gate=not_passed; subset_evidence_is_not_product_acceptance
```

私有证据在 `review/runtime-private/protected-catalog-{30,33}-catalog1/`，包含实际 OBS 查询、场景读取快照、各独立进程 stdout/stderr、退出码、登记文件与摘要。受保护文件不会提交；测试登记输入的明文 pin 只用于显式登记，不是加载回退通道。

最终查询 `review/runtime-private/catalog1-final-processes.json` 记录 OBS 进程数为 0。git diff --check 无输出，但当前文件未跟踪，该命令不覆盖未跟踪文件；新增 Python 已实际执行，构建边界如上。

## 2026-11-30 更新：CR06/CR11 新服务子集证据

已补新完成记录写入失败和完成响应丢失后的查询验证，见[完成边界](55-p4-completion-failure-and-response-loss.md)。新证据矩阵另存为 p4-evidence-status-completion-boundaries-2026-11-30.csv，本页原矩阵保持历史状态；两项仍未覆盖正式生产通信，不标为正式通过。
