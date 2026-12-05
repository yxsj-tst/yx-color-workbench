# P2-CASE-MAGEWELL-SIGNAL-01 review（第二轮重核）

- 对象 commit 或 patch 摘要/原始任务与设计：被审 head `ce886c8e4b1879a2d148fd6715fd0aa43b82ff51`（`ce886c8`，与 `origin/codex/p2-case-magewell-signal-01` 相同）。`056a163` 为代码修复，`ce886c8` 为文档/证据提交（相对 `056a163` 只改 README、`docs/04`、`docs/121`、任务卡、审查包）。上一轮被审 head 为 `18040b7`；基线 `origin/main` = `34c778cb47f7aa645900dfb3a0342fd408b657af`；分支 `codex/p2-case-magewell-signal-01`，PR #73，Issue #74。已读 `AGENTS.md`、`docs/engineering/README.md`、`review.md`、`testing.md`、`templates/review.md`、任务卡、审查包、`docs/121`、三份摘要、探针、verifier、单测；用 `git diff 34c778c...HEAD` 读精确 diff（12 路径、1288 insertions、2 deletions，无 `contracts/`）。
- 执行者/上下文/独立性：`dsh-review.p2-case-magewell-signal-01.r1`（同一 review context 的重核）；独立上下文，非作者、非 QA。未修改源码/测试/其他文档，未 commit/push/发评论，未启动或操作 OBS，未运行真机探针；只读复核作者已有 `review/runtime-private/p2-case-magewell-signal-fix3/` 原始输出。工作区有 QA 未跟踪文件（如 `P2-CASE-MAGEWELL-SIGNAL-01-qa.json`、`-qa1-summary.json`、`-qa2-summary.json`、`-qa.md` 等）及本 review 两份产物；QA 文件不属本轮对象、未作为证据、未改动。
- 检查范围（AC 符合性/实现正确性）：上一轮 6 项修复是否真正关闭；AC-01..AC-04 与范围/非目标；失败状态与证据边界（不升级 DirectShow metadata，不关 `p2_gate`，不称 `isolation_pass`）；fail-closed、六帧窗口、schema v0/v1/v2 分派、字段白名单与隐私、生成期 verifier、拒绝覆盖、`git ls-files` 默认枚举、`-O` 拒绝、单测边界。

## 本地复核命令与结果

- `git rev-parse HEAD` → `ce886c8e4b1879a2d148fd6715fd0aa43b82ff51`；`git diff --stat 34c778c...HEAD` → **12 files changed, 1288 insertions(+), 2 deletions(-)**。
- `python -B -m unittest discover -s product/tests -p "test_*.py"` → **Ran 348 tests, OK**，退出码 0。
- `python -B -m unittest discover -s product/tests -p "test_p2_case_magewell_signal_evidence.py" -v` → **32 OK**（含 `main`/覆盖拒绝/验证失败/无效 run id/`-O` 子进程测试）。
- `python -B tools/ci/run_checks.py --suite portable` → **pass**，末尾 `OBS_runtime_device_delivery=not_run`，退出码 0。
- `python -B tools/verify_p2_case_magewell_signal_evidence.py` → 退出码 0；仅验证 `git ls-files` 中的三份摘要：`author` v0（`7629aff0…18f1`）、`fix2` v1（`8d8472e4…612e`）、`fix3` v2（`58033fe9…7e06`）；未跟踪的 QA1 摘要不在默认输出。
- `python -B tools/verify_p2_case_magewell_signal_evidence.py --include-untracked` → 按设计包含 QA1 后因 `run_id=qa1` 不符合 v1 pin 而退出 1；该 QA 文件不是本轮对象，属预期 fail-closed。
- 只读复核 `fix3` 私有原始输出：6 帧、每帧 12,441,600 字节；逐对 `YDIF` 为 `2.32809 / 0 / 2.32911 / 0 / 2.32951`，2 对全零、3 对非零；摘要 `ydif_max=2.32951`、`udif_max=0.671404`、`vdif_max=0.698897`，与原始输出和 verifier 反推一致；未运行探针。

## AC 逐条结论

| AC | 结果 | 证据与说明 |
|---|---|---|
| AC-01 | pass | `fix3` 摘要：`status=OK`、`class=Camera`、VID/PID `2935:0015`、`usb_parent_present=true`；完整 InstanceId 只在 Git 忽略的 `review/runtime-private/.../pnp.json`，`git check-ignore` 确认；未进 Git。“USB 父节点在线”仍由 Parent 属性非空间接得到，未查询父设备 Status（限制）。 |
| AC-02 | pass | `fix3` 摘要与原始输出：3840×2160、requested 60000/1001、reported 59.94、NV12、8-bit、tv/limited；`color_metadata_verbatim="tv, bt470bg/bt709/unknown"`，`color_interpretation_confirmed=false`；未升级 transfer/primaries/matrix。 |
| AC-03 | pass | `fix3` v2：6 帧、单帧 12,441,600 字节、5 对 `pair_deltas`、2 对全零、至少一对非零；公开 `ydif_max/udif_max/vdif_max` 由 verifier 从逐对值反推一致，`identical_consecutive_pairs` 与全零对数一致；不含帧哈希/像素。原始输出与摘要 SHA-256 `58033fe9…7e06` 一致。AC 修订仍待负责人确认（流程项）。 |
| AC-04 | pass | 两份历史摘要 v0/v1 按精确文件名+SHA-256+run_id pin；新两帧/只有最大值的 v0/v1 被拒；v2 由 `_verify_pair_deltas` 校验；无参数 verifier 只取 tracked；`-O` 导入即拒绝；348/32 单测通过。 |

## 修复复核与版本（上一轮 6 项关闭复核）

| 上一轮发现 | 状态 | 本轮证据 |
|---|---|---|
| 1（高）α6400 30p 写成事实、29.97 对照无原始输出 | 关闭 | README/docs/04/docs/121/任务卡/审查包均改为“59.94 窗口内观察到成对重复帧、上游源率与原因未确认”；30p 只作为待验证假设；相机型号标为用户口头说明、设备未确认（`camera_model_confirmed=false`）；29.97 临时对照明确撤回。 |
| 2（中）新 v0 摘要绕过六帧规则 | 关闭 | `verify_file` 对 v0/v1 检查文件名、run_id、SHA-256（`LEGACY_V0/V1`）；`test_verifier_rejects_new_v0_summary`/`new_v1`、`test_verify_file_rejects_legacy_copy_under_new_name`/`modified_legacy_bytes` 通过；默认三份摘要仅为 author/fix2/fix3。 |
| 3（低）公开摘要只有最大值、逐对不可复核 | 关闭 | v2 公开 `pair_deltas`（5×3）与 `*_max`；verifier 反推最大值、全零对数、`changing_frames`；`fix3` 摘要与原始输出一致；文档/任务卡 AC-03 同步。 |
| 4（低）任务卡/审查包 tip 与推送状态过期 | 关闭 | 任务卡记录代码 tip `056a163`、PR head 以远端为准，删除“未推送”；审查包更新提交序列；本轮被审 head `ce886c8` 与 origin 一致。 |
| 5（低）默认 verifier 验证未跟踪摘要 | 关闭 | `tracked_summaries()` 用 `git ls-files -z` 只取已跟踪摘要；无参数输出只有 author/fix2/fix3，QA1 未进入；`--include-untracked` 为显式选项。 |
| 6（低）`main` 无单测、`-O` fail-open | 关闭 | 新增 `main`（验证失败不发布、拒绝覆盖、无效 run id、成功发布 v2）、`collect_ffmpeg` 缺失、`-O` 子进程拒绝测试；32/348 OK，`-O` 测试通过。 |

## 发现

无阻塞发现。上一轮 6 项均已关闭，未发现新的阻塞性问题；AC-01..AC-04 均有当前 head 的证据。

### 非阻塞备注（不计入 open_findings，不阻塞本轮 review）

- `tools/run_p2_case_magewell_signal_probe.py:8` 的模块 docstring 仍写“two muxed output frames”，与 `FRAMES_READ=6` 不符；建议后续改为 six。
- `docs/engineering/tasks/P2-CASE-MAGEWELL-SIGNAL-01-review-package.md:25` 写无参数 verifier“只校验 author 与 fix2 legacy 摘要”，实际还会验证 `fix3`（v2）；建议补一句“另含当前 v2 摘要”。
- `docs/121-p2-case-magewell-signal-2026-12-05.md:33` 的“修正版真机重采尚未执行”是当时快照，后续 `fix1/fix2/fix3` 已执行；建议标“当时”以免与后文冲突。
- 加固建议（低风险，不影响当前证据）：`verify_file` 对 v2 不校验文件名，v2 内容放在 legacy 文件名下会被接受；默认 `tracked_summaries` 用 `git ls-files` 枚举但读取工作区字节，已跟踪但未提交的 v2 修改可能被当作 committed 验证。可考虑对 legacy 文件名强制 v0/v1，或用 `git show HEAD:path`/clean 检查读取提交字节。
- `--include-untracked` 目前未纳入单测；`verify_summary` 内存接口对 v0/v1 只 pin run_id、不 pin 文件/hash（公开 CLI 的 `verify_file` 已 pin），属可选加固。
- AC-03 的两帧→六帧修订仍待负责人确认；QA 尚未在新 head 重跑真机/复核，均为签收前流程项，不构成本轮技术 review 的阻塞。

## 未检查/未测及原因

- 未运行真机探针（QA 负责，本轮只读复核作者 `fix3` 原始输出）；未启动/操作 OBS；未验证 OBS source format、Sony→Magewell→OBS 全链、相机型号/固件/PP/菜单/InfoFrame/10-bit/HLG/Log。
- 未运行 `windows` 套件、native、GPU/安装验证；只跑 portable。
- 未访问 GitHub API/PR #73/Issue #74 实际状态；只依据本地 refs、任务卡链接和用户提供的 head。PR/Issue 平台状态保持未核实。
- `review/runtime-private/` 为 Git 忽略内容，换机/克隆后不能复核原始逐对值；QA 未跟踪文件未用于本轮结论。
- AC-03 负责人确认、QA 重跑与合并授权未完成；本 review 不代替这些环节。

## 结论

**reviewed（pass）**：上一轮 6 项均已关闭；AC-01、AC-02、AC-03、AC-04 通过；无阻塞发现，`open_findings=0`。上述非阻塞备注建议后续清理，不影响当前 AC、证据边界或 fail-closed 结论。本结论不代替 QA、不构成 OBS 运行/发布/安装/P2 Gate 通过；`p2_gate=false`、`isolation_pass=false` 保持；AC-03 修订、QA 重跑与合并授权仍需负责人/QA 完成。
