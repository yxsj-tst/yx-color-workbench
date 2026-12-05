# P2-CASE-MAGEWELL-SIGNAL-01 审查包（第二轮）

- 对象commit或patch摘要/原始任务与设计：PR [#73](https://github.com/yxsj-tst/yx-color-workbench/pull/73)，分支 `codex/p2-case-magewell-signal-01`；任务 Issue [#74](https://github.com/yxsj-tst/yx-color-workbench/issues/74)。基线 `origin/main` = `34c778cb47f7aa645900dfb3a0342fd408b657af`。提交序列：`63e4182`（首版）、`b82faee`（记录 PR）、`4b7704a`（第一轮修复）、`7fba04e`（六帧窗口/schema v1/`fix2`）、`18040b7`（首轮文档）、`056a163`（第二轮 review 修复：`pair_deltas`、v0/v1 绑定、tracked 枚举、`-O` 拒绝、`main` 单测、`fix3` 证据）。本包随 PR #73 的后续文档提交推送；PR head 以远端为准。
- 执行者/上下文/独立性：**作者上下文**。本包只整理修复与证据，不是独立 review、不是 QA；独立结论以 `docs/engineering/tasks/P2-CASE-MAGEWELL-SIGNAL-01-independent-review.md` 与 `-qa.md` 为准。
- 已发生的独立结论：
  - 首轮 review（`b82faee`）FAIL：standards 3 硬违规 + 1 判断项；spec 3 阻塞。首轮 QA FAIL（verifier 接受敏感字段）。
  - 第二轮 review（`dsh-review.p2-case-magewell-signal-01.r1`，`18040b7`）changes_requested：6 项（高 1、中 1、低 4），见下表。
  - 第二轮 QA（`dsh-qa.p2-case-magewell-signal-01.r1`，`18040b7`）AC-01..04 通过、真机 `qa1` 6 帧/2 对重复；但基于修复前版本，需在新 tip 重跑。
- 第二轮 review 发现与本轮修复：

  | 发现 | 处理 | 位置/证据 |
  |---|---|---|
  | 1（高）把“α6400 30p”写成事实超出证据；29.97 对照无原始输出 | 撤回 30p 归因与 29.97 对照，只保留“59.94 窗口内观察到成对重复帧、上游源率未确认”；相机型号标为用户口头说明、设备未确认 | README、`docs/04`、`docs/121`、任务卡、探针注释 |
  | 2（中）新 v0 摘要可绕过六帧规则 | v0/v1 只在该任务的确切文件名+SHA-256+run_id 下接受；新增两帧或“只有最大值”摘要一律拒绝；补负向单测 | verifier `LEGACY_V0/V1`、`verify_file` |
  | 3（低）公开摘要只有最大值，逐对值不可从 Git 复核 | v2 公开 `pair_deltas`（5×3）与 `ydif_max/udif_max/vdif_max`；verifier 反推最大值与全零对数 | 探针 `parse_ffmpeg_probe`、verifier `_verify_pair_deltas` |
  | 4（低）任务卡/审查包 tip 与推送状态过期 | 任务卡记录代码 tip `056a163`、PR head 以远端为准；删除“未推送”表述 | 任务卡、本包 |
  | 5（低）默认 verifier 会验证未跟踪摘要 | 默认用 `git ls-files` 枚举已提交摘要；`--include-untracked` 显式开启 | verifier `tracked_summaries` |
  | 6（低）`main` 无单测、`python -O` 下 fail-open | 补 `main`/`collect_ffmpeg`/覆盖拒绝/验证失败/无效 run id 单测；verifier 在 `-O` 下拒绝导入运行 | 单测 `P2CaseMagewellProbeMainTests`、`P2CaseMagewellOptimizedModeTests` |

- 验证（2026-12-05，Windows 本机；命令均在仓库根执行）：
  - `python -B -m unittest discover -s product/tests -p test_p2_case_magewell_signal_evidence.py -v` → **32 OK**。
  - `python -B -m unittest discover -s product/tests -p test_*.py` → **348 OK**。
  - `python -B tools/ci/run_checks.py --suite portable` → pass（`OBS_runtime_device_delivery=not_run`）。
  - 真机 `fix3`（v2）：6 帧、单帧 `12,441,600` 字节、2 对全零、3 对非零；`YDIF` 逐对 `2.32809 / 0 / 2.32911 / 0 / 2.32951`；`YDIF_max=2.32951`、`UDIF_max=0.671404`、`VDIF_max=0.698897`；`changing_frames=true`；摘要 SHA-256 `58033fe9a1d40dc0fd508a89140be34853e0f722d00b727150eb4bb8b20e7e06`。
  - 无参数 verifier 只校验 `git ls-files` 中的 `author`（v0）、`fix2`（v1）与 `fix3`（v2）摘要，均通过；`--include-untracked` 才会碰工作区未跟踪文件。
- 证据边界：
  - 59.94 是 DirectShow 协商值；窗口内出现成对重复帧只说明采集路径会重复输出，上游输出率与原因未确认，不能当作真实 60fps 源。
  - 相机型号/固件/PP/HDMI 菜单/InfoFrame、transfer/primaries/matrix、OBS source format 与处理位置均未取证；`p2_gate=false`、`isolation_pass=false`。
  - AC-03 由“两帧”改为“6 帧窗口”属验收条件修订，技术上是收紧，但仍需负责人在签收前确认。
- 结论：第二轮 review 的 6 项已修复，等待独立重核与 QA 重跑；未签收、未合并。
