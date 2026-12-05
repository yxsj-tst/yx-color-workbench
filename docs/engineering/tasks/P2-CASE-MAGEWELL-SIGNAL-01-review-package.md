# P2-CASE-MAGEWELL-SIGNAL-01 审查包（第二轮）

- 对象commit或patch摘要/原始任务与设计：PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)，分支 `codex/p2-case-magewell-signal-01`；任务 Issue [#74](https://github.com/yxsj-tst/yx-color-workbench/issues/74)。第二轮候选实现 tip `7fba04ef5caa7eff0d8dee0bf48b900f832b99b9`（短号 `7fba04e`），基线 `origin/main` = `34c778cb47f7aa645900dfb3a0342fd408b657af`。提交序列：`63e4182`（首版探针/证据/单测）、`b82faee`（记录 PR）、`4b7704a`（第一轮修复：fail-closed、字段白名单、G2）、`7fba04e`（六帧窗口、schema v1、`fix2` 真机证据）。`git diff --name-status main...7fba04e`：11 路径（README、`docs/04-evidence-and-open-questions.md`、`docs/121-p2-case-magewell-signal-2026-12-05.md`、两份证据摘要、任务卡、审查包、单测、`tools/ci/checks.json`、探针、verifier）。**无 `contracts/`。**
- 执行者/上下文/独立性：**作者上下文**（2026-12-05 接手会话）。本包只整理修复与证据，**不是独立 review，也不是 QA**；第二轮独立审查与 QA 由负责人授权的独立执行者完成，不得复用作者本地结论冒充签收。
- 首轮独立结论（2026-12-05，针对 `b82faee`）：review 未通过 —— standards 3 个硬违规 + 1 个判断项（非零退出被接受、真实设备探针误标 G1、缺少关联 Issue、测试重复构造）；spec 3 个阻塞（额外 signalstats 样本、写摘要前未跑 verifier、verifier 无字段白名单）。QA 独立结论 `FAIL`（verifier 接受 `serial_number`、完整 `instance_id`、`frame_sha256` 等敏感字段）。
- 修复与首轮问题对应：

  | 首轮问题 | 修复 | 位置 |
  |---|---|---|
  | 通用命令执行器接受退出码 1 | 任何非零退出即 `RuntimeError`，不产证据 | 探针 `_run` |
  | 额外 signalstats 样本可把未写出帧的差算成“有变化” | 每帧恰好一个样本；首帧差必须为 0；不匹配即拒绝 | 探针 `parse_ffmpeg_probe` |
  | 写摘要前未跑 verifier、设备常量未在生成阶段强制检查 | 写公开摘要前调用 `verify_summary`；采集阶段拒绝非 `2935:0015`；已存在摘要拒绝覆盖 | 探针 `main`/`collect_pnp` |
  | verifier 不拒绝额外字段 | 顶层/`device`/`stream` 递归字段白名单；`run_id` 与私有路径绑定 | verifier |
  | 真实设备输入探针标为 G1 | 改标 G2，QA 要求真实宿主/设备 | 任务卡 |
  | 测试重复构造 summary | 统一 `_summary()` 辅助函数 | 单测 |
  | 任务卡无关联 Issue | 已建 Issue #74 并回链任务卡 | 任务卡 |

- 第二轮真机发现（首轮 review/QA 未覆盖，作者修复）：

  | 发现 | 处理 | 证据 |
  |---|---|---|
  | α6400 的 4K 源为 30p；请求 59.94 时 DirectShow 成对重复帧，两帧 liveness 会随机误判冻结 | 改为 6 帧窗口：每帧一个统计样本、记录完全相同的连续帧对数、至少一对不同才判活；AC-03 同步改写 | `--run fix1` 两帧相同被 fail-closed 拒绝；29.97 对照连续 4 帧均不同；`--run fix2` 6 帧/2 对重复/最大 `YDIF=2.3286` |
  | 摘要形状随窗口变化 | schema 升为 `yx-cwb.p2-case-magewell-signal.v1`；`v0` 摘要只按 legacy 形状校验，不用于新结论 | verifier 无参数运行时同时校验 v0/v1 并标注 legacy |

- 验证（2026-12-05，Windows 本机；命令均在仓库根执行）：
  - `python -B -m unittest discover -s product/tests -p test_p2_case_magewell_signal_evidence.py -v` → **19 OK**（退出码、设备身份、额外/缺失样本、首帧差、帧尺寸、静态窗口、重复计数一致性、敏感字段、run-id 失配、非常量流等）。
  - `python -B -m unittest discover -s product/tests -p test_*.py` → **335 OK**。
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）。
  - 真机 `fix2`：6 帧、单帧 `12,441,600` 字节、2 对完全相同的连续帧、`YDIF=2.3286`、`UDIF=0.67253`、`VDIF=0.699275`、`changing_frames=true`；摘要 SHA-256 `8d8472e457ec2636571807c15e519ced8f51cdd9e3786503366a655e8e30612e`。
  - 离线 verifier 无参数运行时同时通过 `author`（v0 legacy，`7629aff0…18f1`）与 `fix2`（v1，`8d8472e4…612e`）；探针未启动 OBS。
- 已知证据缺口：
  - 相机型号、Picture Profile、HDMI InfoFrame、transfer/primaries/matrix、OBS source format 与处理位置均未取证；`p2_gate=false`、`isolation_pass=false`。
  - 协商到的 59.94 只证明接口与采集卡能力；α6400 源为 30p 的结论来自重复节奏与 29.97 对照，不是相机菜单取证。
  - 历史两帧摘要（v0）差分数值归属错误，已按原文保留并在 [docs/121](../../121-p2-case-magewell-signal-2026-12-05.md) 记更正。
- 建议第二轮 review 重点：六帧窗口与重复帧计数是否能真正区分冻结/重复；`select` 是否改变帧内容或时间基准；schema v0/v1 分派是否留下绕过路径；AC-03 从两帧改为 6 帧是否仍在原任务意图内；白名单是否遗漏合法字段。
- 结论：修复与真机重采完成，仍需第二轮独立 review 与 QA；在两者通过并获合并授权前不签收、不合并。
