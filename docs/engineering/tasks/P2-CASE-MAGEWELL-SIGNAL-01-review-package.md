# P2-CASE-MAGEWELL-SIGNAL-01 审查包（第二轮）

- 对象commit或patch摘要/原始任务与设计：PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)，分支 `codex/p2-case-magewell-signal-01`。第二轮候选 tip `4b7704afb54dd8a6c5e77b5415fbf37ce397db28`（短号 `4b7704a`），基线 `origin/main` = `34c778cb47f7aa645900dfb3a0342fd408b657af`。提交序列：`63e4182`（首版探针/证据/单测）、`b82faee`（记录 PR）、`4b7704a`（本轮修复）。`git diff --name-status main...4b7704a`：9 路径（README、`docs/04-evidence-and-open-questions.md`、`docs/121-p2-case-magewell-signal-2026-12-05.md`、证据摘要 JSON、任务卡、`product/tests/test_p2_case_magewell_signal_evidence.py`、`tools/ci/checks.json`、探针与 verifier）。**无 `contracts/`。** 本地未推送，PR #73 head 仍为 `b82faee`。
- 执行者/上下文/独立性：**作者上下文**（2026-12-05 接手会话）。本包只整理修复与证据，**不是独立 review，也不是 QA**；第二轮独立审查与 QA 需负责人另行授权执行者，且不得复用作者的本地结论冒充签收。
- 首轮独立结论（2026-12-05，针对 `b82faee`）：review 未通过 —— standards 3 个硬违规 + 1 个判断项（非零退出被接受、真实设备探针误标 G1、缺少关联 Issue、测试重复构造）；spec 3 个阻塞（额外 signalstats 样本、写摘要前未跑 verifier、verifier 无字段白名单）。QA 独立结论 `FAIL`（verifier 接受 `serial_number`、完整 `instance_id`、`frame_sha256` 等敏感字段）。原始记录已写入任务卡。
- 本轮修复与首轮问题对应：

  | 首轮问题 | 修复 | 位置 |
  |---|---|---|
  | 通用命令执行器接受退出码 1 | 任何非零退出即 `RuntimeError`，不产证据 | `tools/run_p2_case_magewell_signal_probe.py` `_run` |
  | 额外 signalstats 样本可把未写出帧的差算成“两帧有变化” | `select='lte(n,1)'` 把滤镜图限制为写出的两帧；解析器要求每项恰好两个样本、首帧差必须为 0 | 探针 `collect_ffmpeg`/`parse_ffmpeg_probe` |
  | 写摘要前未跑 verifier、设备常量未在生成阶段强制检查 | 写公开摘要前调用 `verify_summary`；已存在摘要拒绝覆盖 | 探针 `main` |
  | verifier 不拒绝额外字段 | 顶层/`device`/`stream` 递归字段白名单；`run_id` 与私有路径绑定 | `tools/verify_p2_case_magewell_signal_evidence.py` |
  | 真实设备输入探针标为 G1 | 改标 G2，QA 要求真实宿主/设备 | 任务卡 |
  | 测试重复构造 summary | 统一 `_summary()` 辅助函数 | 单测 |
  | 任务卡无关联 Issue | **未修复**：GitHub 无对应 Issue，补建需授权 | 任务卡 |

- 验证（2026-12-05，Windows 本机；命令均在仓库根执行）：
  - `python -B -m unittest discover -s product/tests -p test_p2_case_magewell_signal_evidence.py -v` → **15 OK**（含退出码、设备身份、额外样本、首帧差、帧尺寸、敏感字段、run-id 失配、非常量流等负向用例）。
  - `python -B -m unittest discover -s product/tests -p test_*.py` → **331 OK**。
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）。
  - 同一滤镜链的离线管道校验（`ffmpeg -f lavfi -i testsrc ... select='lte(n,1)',signalstats,metadata=print -frames:v 2 -f framemd5`）→ 2 个 `YDIF` 样本、2 条 framemd5 帧、首帧差 0。
  - 加固后的 verifier 仍接受已提交的 `P2-CASE-MAGEWELL-SIGNAL-01-author-summary.json`，SHA-256 不变：`7629aff0f56fbc9b6567b85fecc338728a05b4f188a0fc5afa6139ce9bbc18f1`。
- 已知证据缺口（会阻塞签收）：
  - 修正版探针的真机重采未执行。2026-12-05 复核时用户 OBS（`C:\Program Files\obs-studio\bin\64bit\obs64.exe`）正在运行，可能占用 `USB Capture HDMI 4K Pro`；按边界未启动、未关闭、未操作该 OBS。
  - 历史摘要中的 `YDIF=3.53972` 取自未写进 framemd5 的第三个滤镜样本；两个实际输出帧为 `YDIF=3.4851`。历史文件与哈希按原样保留，[docs/121](../../121-p2-case-magewell-signal-2026-12-05.md) 已追加复核更正。
  - 相机型号、Picture Profile、HDMI InfoFrame、transfer/primaries/matrix、OBS 处理位置均未取证；`p2_gate=false`、`isolation_pass=false`。
- 建议第二轮 review 重点：`select` 是否改变帧内容或时间基准；严格“恰好两样本”是否会在合法 dshow 输出下误拒（需真机重采确认）；白名单是否遗漏合法 schema 字段；首帧差必须为零是否符合 signalstats 语义。
- 结论：修复完成度以第二轮独立 review 与 QA 为准；当前不签收、不推送、不合并。缺独立执行者时保持 pending。
