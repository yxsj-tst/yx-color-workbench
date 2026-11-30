# P4 接纳门禁与 GPU 参数链的隔离衔接

2026-11-30。实验适配器，P4 仍未通过。

## 本轮结果

OBS 30.0.0 / 33.0.3 各执行两种格式（sRGB RGBA8、raw RGBA16F）、42 个请求，只有 6 次有效参数更新。每端 36 个非变更步骤（32 个拒绝/解析拒绝，4 个重复或查询）均保持原始像素逐字节不变，obs_source_update 次数和 update 回调计数也不增加。

有效序列为 1→0.5→0.25→1，各级只增加一次 revision/update；恢复到 1 后逐字节等于初始基线。RGBA8 相对独立 CPU 算式最大误差 1，half 与 alpha 为 0，沿用固定阈值。

另有每端 6 次原生防线检查：绕过前级判断而强制递交错误源 UUID、过期 revision、只读权限请求，原生侧仍拒绝且像素不变。这是执行侧有限核对的证据，不是原生侧完整实现了全部请求协议。

## 如何衔接已有代码

保留并直接调用已有 command_request_codec 和 IsolatedCommandServer：严格解析原始请求，核对四元身份、输入摘要、兼容性、期望 revision、可信会话布尔权限、重复命令和冲突命令 ID。旧代码没有改动，现有 test_command_request_dispatch.py 的 16 项回归通过。

已有整数请求 profile 明确标注 scratch/no-render，不能直接称为调色协议。本轮新建受信实验适配器：仅将新接纳的 scratch a 映射为私有 lab_gain=a/100，b 固定 0；重复接纳回执不会触发第二次 GPU 更新。原 profile 和 compatibility 没有修改，state_hash 仍是整数状态摘要，不是 GPU 像素或正式调色状态摘要。实验映射不能作为生产 API。

原生辅助进程注册一个持续私有源和滤镜，运行真正的 .update→uniform→像素读回。源 UUID 和滤镜 UUID 从运行中的对象取得，后者暂作为实验 filter_instance_id 代理；installation/context 是受信启动器固定的实验标识，不是从真实 OBS 前端场景集合重新读取。没有宣称正式持久 filter_instance_id、上下文复制冲突检查已经接入渲染链。

原生执行侧在调用 obs_source_update 前重新核对当前源/滤镜 UUID、绑定四元组、期望 revision、实验输入/兼容性、受信权限布尔值及 payload 范围。这里不独立实现严格原始 JSON 解码、语义摘要、完整命令去重或产品身份验证；这些判断由现有接纳器完成。执行侧重读是有限 backstop。

接纳结果、server 状态变化、原生 update 调用次数、延迟回调状态和 GPU 像素分别记录。已有响应保持 accepted/pending 和 write_gate=blocked，没有升级成 committed 或正式 ready。

## 固定测试序列

tests/reference/gpu-admission-gate-profile.v0.json 在运行前固定 21 步及阈值。每种格式先捕获 gain=1 基线，再执行：

- 四元组任一项错误：installation、context、source、filter 分别拒绝。
- 只读、无读取权限、错误输入摘要、错误兼容性、未来/过期期望 revision 拒绝。
- 有效 gain 0.5、相同命令重试、同 ID 改 payload 冲突、再次过期请求。
- 强制穿过前级的原生错误源/过期 revision 检查。
- 有效 gain 0.25、过期请求、恢复 gain 1。
- 无读取权限、畸形 JSON、查询旧命令；强制穿过前级的原生只读请求。

精确步骤见 profile。每步都跨越真实视频 tick，等待实际回调 revision 后捕获 first/repeat，两次必须相同。未变更步骤不仅要求符合 CPU 图案，更要求与前一步逐字节一致，并核对原生 update 调用数和 .update 次数都未增加。GPU 有效更新的 3 个步骤在每种格式上分别执行一次；两个格式独立进程运行，没有客户 OBS。

## 复核命令与输出原文

在新仓库根目录 PowerShell；重跑换新 run 名，现有目录不会覆盖：

```powershell
.\tools\build_gpu_identity_probe.ps1 -AdmissionGate
python -B tools/run_gpu_admission_gate_probe.py --version 30 --run gate2
python -B tools/run_gpu_admission_gate_probe.py --version 33 --run gate2
python -B tools/verify_gpu_admission_gate_evidence.py --run gate2
python -B -m unittest discover -s tools -p test_command_request_dispatch.py
```

原始输出摘要：

```text
gpu_gate_summary: obs=30, formats=2, requests=42, updates=6, rejected_or_nonmutating=36, native_bypass_rejections=6, obs64_launched=0
gpu_gate_summary: obs=33, formats=2, requests=42, updates=6, rejected_or_nonmutating=36, native_bypass_rejections=6, obs64_launched=0
gpu_gate_evidence: obs=30, requests=42, updates=6, nonmutating_pixel_difference=0, nonmutating_steps=36, native_bypass_rejections=6/6, cpu_rgb_error=1, alpha_error=0, identity_restore_equals_baseline=True
gpu_gate_evidence: obs=33, requests=42, updates=6, nonmutating_pixel_difference=0, nonmutating_steps=36, native_bypass_rejections=6/6, cpu_rgb_error=1, alpha_error=0, identity_restore_equals_baseline=True
scope=existing_scratch_admission_trusted_lab_bridge_native_backstop; production_identity_authority_atomicity_and_delivery=unverified
................
----------------------------------------------------------------------
Ran 16 tests in 0.011s

OK
```

新增 EXE SHA256：9d9dbedbc8352977c8ab018981d43027745d47919e088c36adf966fe28a2e408。review/runtime-private/gpu-admission-{30,33}-gate2/result.json 固定 EXE、effect、profile、运行库及接纳器/codec/驱动/原生代码的哈希。每个请求保留原始 JSON、可信实验 ticket、接纳响应、前后 server 状态、原生回执、settings、callback 次数、输入与 first/repeat buffer、stdout/stderr。

独立脚本不运行 driver 或再次执行写入，按固定序列独立重建应有 a/revision/update 次数，核对严格原始请求、响应格式、真实 tick、原生记录、未变更像素一致性、恢复基线及独立 CPU 数学。gate1 为补充原始请求与 Python 源码哈希之前的中间证据，最终使用 gate2。

## 仍未证明的部分

实验 ticket/response 使用受信私有文件邮箱，不是正式 IPC，不带本轮自己的 DACL、对端认证或防篡改；不将此前只读管道身份门禁的证据自动套用到这条写路径。可信权限由嵌入测试传入，不能当作已完成技师角色授权。

接纳器先记录易失整数状态，再等待原生执行证据。本轮只有成功执行和写前拒绝，没有覆盖接纳后执行失败、响应丢失、崩溃或 server/native 分歧；因此不能承诺原子事务、失败回滚、保存完成或可自动重试。失败时夹具停止，不尝试修补/重放，但尚无产品级对账实现。

实验对象没有其他写入者，未验证并发写入、检查与执行间目标变化、真实场景集合切换、复制/删除冲突或高频参数合并。原生 backstop 的字段读取依赖可信已严格解析的 ticket，不能直接暴露给不可信客户端。

仅 17×9 合成像素，未覆盖本桥的 4K60、相机/HLG/Log、正式调色算法、预览或节目输出。未提交、推送、安装，未启动或关闭客户 OBS。P4 与正式 18 项验收状态不变。

下一步建议在这条实验衔接上验证“前级接纳后原生执行失败/确认丢失”的状态对账，确保未知结果不会被说成成功，也不会自动重放参数。

## 2026-11-30 更新：GPU 执行失败与丢确认对账

两端各 18 场景、28 次只读查询通过，查询像素不变、重放 0；8 场景观察到执行、4 确认未执行、6 保持未知，辅助进程各 4 次预期自退出。新增 11 检查与原 16 项接纳回归通过。详见[故障对账证据](65-p4-gpu-execution-failure-reconciliation.md)。仅易失命令记录和受信实验观察，未完成跨执行器重启/持久提交/生产权限，P4 未通过；下一步关联命令执行记录与已有保存完成确认，证据不足不自动重放。
