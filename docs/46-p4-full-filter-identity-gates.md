# 2026-11-29：真实测试滤镜的完整身份门禁

## 结果

同一新 DLL 在 OBS 30.0.0 / 33.0.3 各通过 13 个身份场景、145 项检查；每端另完成 3 条完整身份保存/查询路径和 2 个错滤镜保存文件负例，各 31 项。每端共 300 项，双端 600 项，其中每端 110 项复用已有恢复门禁，不把检查数量等同于独立场景数量。

状态由空场景的测试字段移入真正的 SDK 测试滤镜 settings。命令、快照、显式恢复和保存确认共同校验安装/上下文/源/滤镜实例四元组，完整身份也进入命令请求摘要和确认记录。同源多个产品类型滤镜一律拒绝，不只检查局部实例 ID 是否重复。

这是隔离测试插件路径，不是正式产品功能交付。P4 整体仍未通过。

## 真实对象与安装锚点

插件包含 OBS 30 官方 SDK 头文件，以 obs_register_source_s 注册 p4-identity-filter；没有手写 obs_source_info 二进制布局。滤镜使用 passthrough/skip 回调，没有调色算法，未验证实际相机画面、GPU 效果或性能。

滤镜创建时保留已有 p4_filter_instance_id，仅缺失时为新实例生成 UUID。显式移除重建产生新 ID；复制 settings 则保留 ID，不能因此视作同一完整身份。

每个隔离便携宿主的安装锚点位于自身 config/obs-studio/yx-p4-installation.json，首次由离线夹具工具以独占创建方式生成，后续复用不覆盖。它不存入场景集合，运行时只读，缺失时不自动生成以绕过旧绑定。请求文件携带四项期望身份，插件从锚点、实时上下文、父源 UUID 和真实滤镜 settings 分别求证。

这些环境变量和路径只是测试配置，不是生产认证或可信路径机制。没有验证安装器、重装/克隆整个目录、跨机器迁移或安装 ID 防篡改。不能声称复制整套安装目录不会复制锚点。

## 命令和保存路径变化

- 启用完整身份实验后，tx_read / tx_command 读写唯一真实测试滤镜，而不是父场景设置；父源身份仍使用父源 UUID，不混用 libobs 的滤镜内部 UUID。
- 先验证请求完整身份和唯一性，再构造完整新状态并更新；参数范围、revision 与幂等回执守卫保留。
- 请求摘要加入 installation_id 和 filter_instance_id，防止只因命令 ID/参数相同就复用其他实例回执。
- 产品快照、恢复点、工作点、恢复意图和保存完成记录追加安装/滤镜 ID；读取时缺少或不匹配即拒绝，不自动猜测旧资料身份。
- 保存回读解析父源的 filters 数组，要求恰好一个产品类型滤镜且实例 ID 匹配，再比较其参数、revision 和回执；只核对父源或参数相同不算完成。
- 完成查询先查完整身份；跨安装或跨滤镜请求得到 identity_mismatch，不沿用已有 committed 结果。

旧未启用完整身份的工具模式仅为历史隔离探针回归保留，不是正式产品可关闭的安全选项，也没有把所有旧登记入口自动迁移为完整身份实现。生产命令入口和身份权限统一仍待后续工作。

## 十三个身份场景

| 场景 | 操作/预期 |
|---|---|
| allow | 四项匹配，允许一次测试参数更新 |
| rename | 真实滤镜改显示名称，实例 ID 保持，允许更新 |
| bad_installation | 请求安装 ID 不匹配，拒绝 |
| bad_context | 请求上下文 ID 不匹配，拒绝 |
| bad_source | 请求源 UUID 不匹配，拒绝 |
| bad_filter | 请求滤镜实例 ID 不匹配，拒绝 |
| copied_source | 复用局部滤镜 ID、但请求属于另一源 UUID，拒绝 |
| missing_anchor | 安装锚点不存在，拒绝、不重建 |
| missing_request | 请求文件不存在，拒绝 |
| rebuild | 运行时移除并重建真实滤镜，新 ID；旧绑定拒绝 |
| missing | 运行时移除滤镜，拒绝 |
| duplicate_same | 复制 settings 创建同源第二个真实滤镜，局部 ID 相同，拒绝 |
| duplicate_distinct | 同源两个真实滤镜、ID 不同，仍拒绝 |

copied_source 是跨源绑定夹具，不是本轮执行的 OBS 原生源复制；此前 libobs 真复制行为证据保留于文档 23。后四项拓扑变化是明确的测试注入，不是扫描时自动修复。拒绝场景没有参数命令更新；不能因此声称测试注入从未增删过对象。

每个拒绝场景同时检查命令、快照、保存文件确认及完成查询被阻止。两正例各 12 项，十一负例各 11 项；其他源/settings、其他集合和锚点/请求文件保持。

## 完整身份保存与负例

每端分别运行：

1. 在真实测试滤镜完成恢复与保存确认，连续两次重连查回 committed_unconfirmed，零重放。
2. 完成之后把请求安装 ID 改为另一 UUID；原完成记录不改，两次查询均 identity_mismatch。
3. 完成之后把请求滤镜实例 ID 改为另一 UUID；同样拒绝复用旧完成结果。
4. 观察文件的参数、revision、回执均与实时滤镜完全相同，但滤镜 ID 错误：不得报告 committed。
5. 同样保持正确参数/回执，但观察文件里出现两个产品滤镜，即使其中一个 ID 正确，仍不得报告 committed。

最后两项采用离线构造的保存观察文件，不是篡改运行中的 OBS 文件。校验器另核对其产品参数和回执确实与真实已加载状态完全相同，避免仅因参数差异而误判通过。观察不到可信一致保存结果时保持 persistence_unknown / disk_live_mismatch，不自动修复或写入。

## 实际命令与证据

```powershell
.\tools\build_frontend_probe.ps1
python -B tools/run_full_filter_binding_probe.py --version 30 --run r1
python -B tools/run_full_filter_binding_probe.py --version 33 --run r1
python -B tools/verify_full_filter_binding_evidence.py
```

完整保存路径两端分别实际使用以下标签（重跑须换标签）：

```powershell
python -B tools/run_persistence_confirm_probe.py --version 30 --run fullSuccess1 --case success --full-identity
python -B tools/run_persistence_confirm_probe.py --version 30 --run fullMismatchinstallation --case success --full-identity --identity-query-mismatch installation
python -B tools/run_persistence_confirm_probe.py --version 30 --run fullMismatchfilter --case success --full-identity --identity-query-mismatch filter
python -B tools/run_persistence_confirm_probe.py --version 30 --run fullDiskfilter --case success --full-identity --disk-identity-mismatch filter
python -B tools/run_persistence_confirm_probe.py --version 30 --run fullDiskduplicate --case success --full-identity --disk-identity-mismatch duplicate
```

33 端用相同标签和 --version 33 执行。首次 fullFirst1 另保留，不计入上述数字。运行器只部署到两套便携宿主，不安装到客户目录。

最终构建并加载的 DLL SHA256：

```text
C4016F6DDC45CD656ECB4C52DF4F42FDD04D0BB51CA28249352277EEEE919036
```

只读验收原始输出：

```text
full_filter_identity: obs=30, identity_cases=13/13, checks=145/145, full_tuple_save_paths=3/3, foreign_result_queries=rejected, wrong_filter_disk_cases=2/2
full_filter_identity: obs=33, identity_cases=13/13, checks=145/145, full_tuple_save_paths=3/3, foreign_result_queries=rejected, wrong_filter_disk_cases=2/2
same_dll_sha256=c4016f6ddc45cd656ecb4c52df4f42fdd04d0bb51ca28249352277eeee919036
scope=real_SDK_scratch_filter_objects; production_installation_lifecycle_auth_renderer_and_concurrency=unverified
```

忽略目录 review/runtime-private/filter-binding-{30/33}-r1-{场景}/ 保存夹具、原四元组、实际请求、events.tsv 和 result.json；每端另有汇总。保存确认记录位于 persistence-{版本}-{上述标签}-success/，含四元组、快照/意图/完成记录、观察负例、begin/query1/query2.tsv 与结果。离线校验独立重算含完整四元组的请求摘要。

## 回归与限制

历史场景字段模式的 revision 工具在新 DLL 上两端各 40 项回归通过，确保未无意改变旧实验摘要语义：

```powershell
python -B tools/run_revision_transaction_probe.py --version 30 --run r3
python -B tools/run_revision_transaction_probe.py --version 33 --run r3
python -B tools/verify_revision_transaction_evidence.py --run r3
```

没有在完整滤镜模式重跑此前全部中断/保存故障矩阵；此前原型结果不能直接当作真实滤镜完整身份模式的故障安全证据。并发中滤镜被替换、严格类型与损坏元数据组合、资源/算法兼容、权限、安装生命周期和断电耐久性未验证。

下一步在完整身份真实滤镜路径重跑进程中断与保存确认故障矩阵，再统一正式命令结果语义。P4 仍未通过。

本轮没有关闭、重启或改写客户 OBS。末次只读检查 OBS 进程数为 0，原客户 PID 30748 已不存在；未观察是谁或如何结束该进程，没有自动重开。未提交、未推送，冻结契约未改。

## 2026-11-29 更新：完整模式故障矩阵已复验

已在同一 DLL 的完整身份真实滤镜路径完成两端各 8 类中断对账和 9 类保存确认故障场景，见[复验记录](47-p4-full-identity-fault-matrices.md)。首次手工滤镜序列化差异已通过 OBS 规范化准备解决，保留严格产品状态和证据不变判据。生产权限、并发、安装生命周期和断电耐久性仍未验证。
