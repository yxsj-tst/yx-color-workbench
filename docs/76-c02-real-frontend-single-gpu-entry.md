# C02-S2c 真实前端到同一原生 GPU 写入口

2026-11-30。状态：单一受控 SDR 夹具中，前端上下文/身份守卫/settings update/GPU uniform/像素读回已在同一原生执行路径接通。属于隔离整合证据，C02/P4 未整体通过，正式命令验收仍 planned。

## 具体改变

新增 c02_frontend_gpu_probe.cpp，沿用本新项目 S2b 的真实 preload/save/event Adapter 与原生 submit，在该入口内完成安装锚点、登记上下文、集合副本数量、当前 scene UUID、实际产品滤镜唯一性/settings ID、revision 和一次性 native_permit 检查，然后唯一调用 obs_source_update。没有 Python 接纳器先改参数，也没有在原生守卫之外另建 GPU 写入口。

native_permit 默认 false，只由原生测试脚本显式准备；每次 submit 尝试消费许可，集合失效事件也清空许可。非 UI owner 在访问许可前被拒绝。返回原集合后，即使 ID 相同，旧 generation 仍被拒绝；显式重新绑定当前代际并准备新许可后，第二次真实更新才可执行。这不代表真实技师身份/认证已实现。

c02_frontend_gpu_render.inc 只承担渲染与读回 Adapter：原始合成输入以自建 texture 输出，实际测试滤镜 update 回调读取 settings，video_render 每次上传 lab_gain，再经真实 OBS 滤镜 helper 和自有 gain effect 出画。原生 submit 的 lab_value 仅是本次夹具映射：初值 0→gain=1，11→0.5，33→0.25，未获准请求的 22 如果错误执行会变黑。这不是产品调色参数或算法契约。

UI owner 的身份/生命周期检查仍在首次 obs_source_update 前完成；视频源的 update 回调在视频 owner 延迟处理。读回只在回调 revision 等于本次预期、视频帧时间更新后进行。UI 阻塞等待的只是受限测试读回任务，不在视频线程调用 frontend API；强引用保持目标源/滤镜至本次任务完成后释放。本轮没有证明跨 owner 真正在途失效竞态。

保留了 S2b 已验证的元数据保存方式：实际加载的自有对象原样发布受支持字段，缺失时不生成。旧 S2a/S2b 源码、DLL/EXE、历史实验目录未修改。

## 最终实验与像素

[原生检查卡](../review/c02-frontend-gpu-acceptance-v0-lab.csv)为 25 个检查名、28 次断言；[像素卡](../review/c02-frontend-gpu-pixels-v0-lab.json)固定 9 个读回点，RGBA8 sRGB、17×9、不透明 alpha，RGB 最大误差 1 码值、alpha 误差 0。未为了通过测试改动这些像素判据。

| 读回点 | 原生 revision / 总更新数 | 预期 gain | 像素关系 |
|---|---|---|---|
| baseline | 0 / 0 | 1 | 与独立 CPU 参考核对 |
| applied | 1 / 1 | 0.5 | 与 baseline 不同 |
| duplicate_rejected | 1 / 1 | 0.5 | 与 applied 逐字节相同 |
| unknown_before | 0 / 1，无产品滤镜 | 1 | 与 baseline 相同 |
| unknown_rejected | 0 / 1，无产品滤镜 | 1 | 与 unknown_before 相同 |
| returned | 1 / 1 | 0.5 | 切回并重载已保存状态，与 applied 相同 |
| stale_rejected | 1 / 1 | 0.5 | 与 returned 相同 |
| rebound | 2 / 2 | 0.25 | 与 applied 不同 |
| blocked | 2 / 2 | 0.25 | 许可已耗尽，与 rebound 相同 |

两端每点 first/repeat 原始字节一致；6 组不变性比较包含 4 组拒写前后比较和 2 组加载一致性比较。另有 A→B、B→A 的真实 changing/cleanup 共 4 次拒写。两次获准更新与像素变化形成正例，避免用“全部拒绝/恒定画面”通过。

独立离线核验器不发请求、不执行 GPU，不调用运行驱动的像素参考。它核对原始 JSON 事件、单 UI owner/独立 video owner、加载 DLL 绝对路径与哈希、源码/effect/OBS 运行库/每个证据文件哈希、真实加载代际、原生 update 计数、callback revision/gain、最终保存参数、每点同帧输入渲染证据、独立 CPU 数学及逐字节不变性。全部滤镜在正常卸载前已销毁，已有集合 SHA256 未变。

## 首轮发现：场景缓存

gpu1 首轮原生检查失败，但 raw buffer 的 CPU 误差已经为 0–1：带滤镜的 scene 可以直接复用当前视频帧已生成的输入缓存，因此手工读回期间 input_draws 增量为 0，并不表示没有输入。最终实现保留增量记录，同时记录真实输入 render 回调的 frame_time 和累计次数；要求该输入确实在本次视频帧渲染、帧时间单调增加，而不是仅因为出现缓存就略过证据。

gpu2 为中间复验；gpu3 是最终代码/manifest 对齐的双端证据。各轮原始目录都保留，没有覆写失败结果。最终独立核验实际通过每点 input_frame_time==frame_time、累计输入渲染递增，并仍要求滤镜 helper 实际调用且 begin/end 配对。

## 可粘贴验收命令

```powershell
# 工作目录 D:/Users/Administrator/Documents/yx-color-workbench
./tools/build_c02_frontend_gpu_probe.ps1
python -B tools/run_c02_frontend_gpu_probe.py --version 30 --run gpu3
python -B tools/run_c02_frontend_gpu_probe.py --version 33 --run gpu3
python -B tools/verify_c02_frontend_gpu_evidence.py --run gpu3
python -B tools/verify_c02_frontend_context_evidence.py --run ctx4
python -B tools/verify_c02_native_binding_evidence.py --run bind3
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

gpu3 已存在；新运行必须换未使用标签，核验器随之使用同一新标签。仅复核现有证据可直接运行 verify 命令。构建覆盖本 S2c DLL 后，应重新运行两端产生对应哈希的证据，不能拿旧 manifest 假装当前构建已验证。

原始输出：

```text
c02_frontend_gpu: obs=30, checks=28, actual_updates=2, unknown_context_not_repaired=True, old_generation_rejected=True, existing_collections_unchanged=True, normal_exit=True
c02_frontend_gpu: obs=33, checks=28, actual_updates=2, unknown_context_not_repaired=True, old_generation_rejected=True, existing_collections_unchanged=True, normal_exit=True
c02_frontend_gpu_evidence: obs=30, checks=28/28, actual_updates=2, pixel_captures=9/9, unchanged_pairs=6/6, lifecycle_rejections=4, cpu_rgb_error=1, alpha_error=0, normal_exit=True
c02_frontend_gpu_evidence: obs=33, checks=28/28, actual_updates=2, pixel_captures=9/9, unchanged_pairs=6/6, lifecycle_rejections=4, cpu_rgb_error=1, alpha_error=0, normal_exit=True
scope=C02_S2c_real_frontend_to_single_native_GPU_entry; authenticated_session_real_input_inflight_races_and_P4_completion=unverified
Ran 16 tests in 0.011s
OK
```

最终 DLL SHA256：6d4e8b05d45f1e84cdd62364dfaf2b37d657bbeb729ba45f2334dd84f8179d08。最终证据为 review/runtime-private/c02-frontend-gpu-{30,33}-gpu3/result.json。S2b ctx4 和 S2a bind3 的双端独立核验仍通过。

## 保留缺口与下一步

同一个受控前端/GPU路径已经存在，不再把“字段相同但两个分离探针”当整合。S2 现有结果只覆盖明确的合成 SDR 输入与当前集合绑定子集：本入口仍需后续统一故障矩阵复验，不能因 S2a 分离故障用例通过，就宣布所有身份缺失/替换/并发路径已在本入口验证。

下一张仅 S3：将实际核实的本机对端/会话登记映射到这个原生 submit 入口，替代当前 timer 脚本准备许可的方式；默认 blocked，重连不继承旧许可，客户端自报角色不能解锁。不得另建一个只在 Python 中变更状态的写入器作为替代。

本轮尚无正式写 IPC、严格原始请求解析与 receipt 去重整合；持久服务绑定三元组、真实相机/采集输入语义及其变化、C01 保存完成记录、CR12 真正在途目标变更、CR16 瞬时观察失败仍待。当前测试只用 RGBA8 不透明 17×9 SDR；未验证浮点/HDR/Log、透明混合、4K60 或性能。声明目录外副本、安装锚点 ACL/抗篡改也未据此证明。

仅启动并正常关闭本轮私有 portable OBS，DLL 只部署私有测试宿主；没有操作客户 OBS，没有提交、推送或安装客户软件。C02 仍 partial_evidence，18 项正式命令验收保持 planned。


## 2026-11-30 更新：C02-S3a

可信启动方预登记身份已通过原生 Win32 核对并接入 GPU 入口，两端各 8 帧/9 点像素通过，见 [本轮证据](77-c02-native-local-session-to-gpu.md)。不是完整技师角色授权系统。下一张仅 S3b 严格命令/回执与幂等查询整合；C02/P4 未整体通过，18 项正式验收仍 planned。最新快照为 review/p4-closeout-worklist-c02-s3a-2026-11-30.csv。
