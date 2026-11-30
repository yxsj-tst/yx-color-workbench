# C02-S2b 真实前端上下文观察与失效

2026-11-30。状态：真实隔离前端到原生 scratch settings 守卫的子集通过。S2/C02/P4 未整体通过。

## 本轮交付

新增独立 c02_frontend_context_probe.cpp 与构建、运行、离线核验工具。使用本新项目的私有 OBS 30.0.0 / 33.0.3，动态解析公开 frontend/core API，不加载到客户 OBS。不修改旧前端探针的行为或历史证据。

Adapter 从真实 preload 回调收到的 yx_c02_context 读取 installation_id、obs_context_id；从真实 SCENE_COLLECTION_CHANGING、CLEANUP、preload、CHANGED、FINISHED_LOADING、EXIT 更新生命周期代际。changing/cleanup/exit 先清空当前有效身份、标记不可用并增加 generation；preload 只读载入身份，不生成 UUID。CHANGED/FINISHED_LOADING 只表示载入阶段结束，不是写授权；缺少身份仍由原生守卫拒写。

原生 UI owner 在实际 obs_source_update 前核对：观察已就绪、身份有效、许可所绑定的 generation 仍是当前值、安装锚点/显式夹具登记/观察上下文一致、声明的隔离集合目录内该 context 唯一且当前集合元数据匹配、实际当前 scene UUID、恰一个产品测试滤镜、settings 产品 ID 和 revision。源和枚举选中滤镜均持强引用并在调用后释放。显示名只辅助核对当前集合，不作为授权凭据。

所有事件、检查和写入在本次测得的同一 UI 线程串行完成。事件回调内的拒写测试在加载状态检查处停止，不访问尚在清理中的源/滤镜。本轮是本地受信夹具发起的 scratch 写入，不是已认证管道请求，也未声称完整 NativeWriteExecutor 已发布。

## 保存元数据：实测修正

ctx1 首轮实际失败：保存回调只读不写时，OBS 保存会重新构造 modules，原有上下文未被重新发布，切回 A 后身份缺失。首轮事件及 initial/final 文件保留，没有覆写成通过结果。

修正为保留实际 preload 获取的自有模块对象强引用，在 saving=true 回调发布同一已有对象；changing 后仍保留用于旧集合最后一次保存，cleanup/preload 时释放旧引用。对象不存在时不创建；没有从请求、显示名或路径生成 ID。正式当前身份在 changing 时仍立即失效，保存引用不能重新打开门禁。

ctx3 增强未知字段测试又暴露格式边界：libobs 的 obs_data JSON 数组只接收对象项，标量数组项会在解析时丢弃。本地 SDK 源码 review/runtime-private/sdk-30/libobs/obs-data.c:488–505 明确跳过非对象项。ctx3 两端失败样本保留；ctx4 使用受支持的对象数组 opaque_fixture.preserve=[{label:original,number:17}]，验证原有字段语义保持。这里不承诺任意 JSON 或字节级格式保真。

## 最终复验

[复验卡](../review/c02-frontend-context-acceptance-v0-lab.csv)在最终 ctx4 前固定，共 15 个检查名、18 次断言（生命周期拒写发生四次）；不是 18 项正式命令验收已经通过。

| 路径 | 实际结果 |
|---|---|
| 初次加载已登记 A | 从真实 preload 得到身份；实际写 value=11、revision=1 |
| 保存 A | generation 不变，已有身份/自有未知字段保留 |
| 复制当前集合文件 | 真实目录扫描得到相同 context 数量 2；下一写拒绝，仍 value=11 |
| 移除本次专属副本 | 仅删除运行器创建且路径固定的测试 clone |
| 切换 A→无身份 B | changing/cleanup 中两次拒写；真实 preload 没有身份，不生成 |
| 保存 B | 仍无 yx_c02_context，不登记、不赋予许可 |
| 切换 B→A | 再两次生命周期拒写；A 的真实 preload 恢复原 ID，但 generation 已改变 |
| 用旧 generation 写 A | stale_generation，仍 value=11 |
| 原生夹具显式重新绑定当前代际 | 第二次真实写 value=33、revision=2，正常保存退出 |

两端各 18/18、2 次实际更新、4 次真实生命周期拒写、3 次真实 preload。运行器核对已有集合文件 SHA256 全部未变；离线核验器独立解析事件、检查时序/单线程/PID/实际加载 DLL 路径、源码和运行库哈希、原生计数、保存文件中的产品实例和最终参数、已知元数据保留与 B 缺失身份。只读复核 S2a bind3 仍两端各 20/20，16 项分发回归通过。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_frontend_context_probe.ps1
python -B tools/run_c02_frontend_context_probe.py --version 30 --run ctx4
python -B tools/run_c02_frontend_context_probe.py --version 33 --run ctx4
python -B tools/verify_c02_frontend_context_evidence.py --run ctx4
python -B tools/verify_c02_native_binding_evidence.py --run bind3
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

ctx4 已保留；新运行换未使用标签，核验用对应标签。运行器会启动自己的私有 portable obs64.exe，以 WM_CLOSE 正常退出；不连接已运行客户 OBS。部署前拒绝该私有宿主已运行时覆盖 DLL。超时仅尝试对本轮 PID CloseMainWindow，报错，不强杀。

原始输出：

```text
c02_frontend_context: obs=30, checks=18, actual_updates=2, unknown_context_not_repaired=True, old_generation_rejected=True, existing_collections_unchanged=True, normal_exit=True
c02_frontend_context: obs=33, checks=18, actual_updates=2, unknown_context_not_repaired=True, old_generation_rejected=True, existing_collections_unchanged=True, normal_exit=True
c02_frontend_evidence: obs=30, checks=18/18, actual_updates=2, lifecycle_rejections=4, real_preloads=3, metadata_preserved=True, unknown_not_repaired=True, stale_return_rejected=True, normal_exit=True
c02_frontend_evidence: obs=33, checks=18/18, actual_updates=2, lifecycle_rejections=4, real_preloads=3, metadata_preserved=True, unknown_not_repaired=True, stale_return_rejected=True, normal_exit=True
scope=C02_S2b_real_frontend_context_to_native_scratch_guard; shared_GPU_executor_session_auth_inflight_races_and_P4_completion=unverified
Ran 16 tests in 0.012s
OK
```

DLL SHA256：722d8b2e5650a3c21f479d1e32c1146f35b7ad613c15c3c54f4f35a7c40c5256。最终证据 review/runtime-private/c02-frontend-context-{30,33}-ctx4/result.json，包含文件、源码、obs.dll 与 frontend API DLL 哈希。ctx1/ctx2/ctx3 原始实验保留，最终结论只依据 ctx4。

## 边界与下一张

本轮新增的滤镜只透传画面；lab_value/revision 是实际 settings 写入，不参与调色渲染。S2a 已有 GPU gain 夹具，S2b 已有真实前端观察，两者目前仍是不同的守卫实现，不能因为字段一致就称“同一 GPU 写入口整合完成”。下一张 S2c 只把本轮上下文 Adapter 与 S2a 绑定检查放到同一原生执行入口，在真实前端里完成参数到 GPU 的正例和切换后的拒写像素证据；不另做平行接纳器来替代整合。

安装锚点/登记由受信测试驱动预置，不证明生产 ACL、技师认证或服务绑定三元组已集成。目录扫描只覆盖声明的私有集合目录；未证明目录外副本、跨所有源的重复实例、恶意并发修改、原子保存、真实输入解释变化或跨 UI/video owner 在途竞态。CR12 只有真实生命周期拒写子集，CR16 临时读取失败仍未关闭；C01 保存确认、C03 预览、C04 性能均未扩展。

本轮仅构建并部署到私有测试宿主，未提交/推送、未安装客户软件、未操作客户 OBS。C02 保持 partial_evidence，18 项正式命令验收保持 planned。


## 2026-11-30 更新：C02-S2c

真实前端与 GPU 写入已在同一受控 SDR 原生入口接通，两端各 28 次检查、9 组像素读回通过，见 [本轮结果](76-c02-real-frontend-single-gpu-entry.md)。下一张仅 S3 可信本机会话到现有入口；C02/P4 未整体通过，18 项正式验收仍 planned。最新快照为 review/p4-closeout-worklist-c02-s2c-2026-11-30.csv。
