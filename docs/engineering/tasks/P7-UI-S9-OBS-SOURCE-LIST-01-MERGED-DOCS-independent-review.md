# P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS review

- 对象commit或patch摘要/原始任务与设计：审查 tip `aa7e6c3d3b9e67a1716f30523d44fb116c31d49f`（短号 `aa7e6c3`，含修复轮），base `origin/main` = `852e7d987f11e2d3904706d0e9176be7acbd8fda`（PR #78 的 merge commit）。首轮审查版本为 `23e85e755c29a2774824d8450b053bbf028ca0df`（`23e85e7 docs(p7-ui-s9): record OBS source-list merge in task card and README`）；修复轮提交 `aa7e6c3 docs(p7-ui-s9): tighten merge-record wording per review observations` 只改 3 个文档文件（`23e85e7..aa7e6c3`：README 2 增 2 删、本卡 3 增 3 删、原卡 1 增 0 删）。相对 base 的完整 diff 仍是 `README.md`（2 增 2 删：第 5 行当前阶段、第 25 行 P7）、`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`（9 增 1 删：第 3 行状态行 + 文末「合并记录」与「阅读提示」）与新增 `docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS.md`（20 行）。权威任务卡为本卡，验收条件 AC-01..AC-03；设计是「状态行改为 merged + 文末追加合并记录 + README 两行回填」，与仓库「历史记录按追加保留」的约定一致。
- 执行者/上下文/独立性（self_review或independent）：implementation `codex-author.p7-ui-s9-obs-source-list-merged-docs`；审查 `dsh-review.p7-ui-s9-obs-source-list-merged-docs.r1`；independent。审查者未参与实现，未修改被审文件，在独立干净 detached worktree（首轮 `C:\Users\Administrator\AppData\Local\Temp\yx-merged-docs-review`、复核轮 `C:\Users\Administrator\AppData\Local\Temp\yx-merged-docs-review2`）读取任务卡、逐文件 diff、PR/评论/CI 与证据哈希；全程只读，未推送、未建 PR、未发评论、未启动 OBS。
- 检查范围（AC符合性/实现正确性）：
  - 需求符合性：AC-01（状态行与合并记录要素、历史段落逐字保留）、AC-02（README 只改两行、无发布/客户可用表述、`isolation_pass` 仍 false 与 F05 仍 `not_run`）、AC-03（diff 范围、portable 与产品测试、不声称实机/客户安装）。
  - 事实核验：PR #78 状态与两个 parent、三条 `yx-cwb-gate:v1` 签收评论的 kind/decision/head/base/evidence 路径与 SHA-256、证据文件实际哈希、评论正文哈希与授权引用的自洽、三个 Actions run 与六个 job；修复轮增量的逐行内容与范围。
  - 夸大检查：是否把 OBS 实机、设备、4K60、HDR、客户安装写成已验证；是否把 `merge_preflight` 的 `eligible_for_manual_merge` 说成仓库内有原文证据。
  - 卫生：`git diff --check`；diff 是否触及 `product/`、`contracts/`、`tools/`、`tests/`、`review/` 或既有证据字节。

## 本机验证记录（2026-12-09）

- 环境：Windows 11 `10.0.26300`；Python 3.12.10；git 2.55.0；gh 2.102.0；本机日期 2026-12-09（-05:00）。首轮 `git worktree add --detach "$env:TEMP\yx-merged-docs-review" 23e85e7` → `HEAD is now at 23e85e7 …`，该 worktree `git status --porcelain` 为空。
- `git diff --name-status origin/main...23e85e7` → `M README.md`、`A docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS.md`、`M docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`；`--stat` 为 3 files changed, 30 insertions(+), 3 deletions(-)。`git diff --name-status origin/main...23e85e7 -- docs/engineering/evidence contracts tools product tests review` → 空。
- `git diff origin/main...23e85e7 -- docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`（`--numstat` 8/1）→ 唯一删除是把第 3 行状态行由 `ready_to_merge` 改为 `merged`，其余为文末追加；AC-01..AC-04（第 11–14 行）、作者测试（第 16 行）、独立 review（第 17 行）、QA（第 18 行）逐字未变。
- `gh pr view 78 --json number,state,mergedAt,mergedBy,headRefOid,baseRefOid,mergeCommit` → `state=MERGED`、`mergedAt=2026-12-09T18:36:26Z`、`mergedBy.login=1997deng-alt`、`headRefOid=3419059ea605b5085af04f69aa10ad2536bb8d31`、`baseRefOid=01e889030a99d2a19abb0909c0536c5e46147c9e`、`mergeCommit.oid=852e7d987f11e2d3904706d0e9176be7acbd8fda`。
- `git cat-file -p 852e7d9` 与 `git rev-list --parents -n 1 852e7d9` → parents 恰为 `01e889030a99d2a19abb0909c0536c5e46147c9e` 与 `3419059ea605b5085af04f69aa10ad2536bb8d31`。
- 三条评论（`gh api repos/yxsj-tst/yx-color-workbench/issues/comments/<id>`，`issue_url` 均为 `.../issues/78`，`user.login` 均为 `1997deng-alt`）：review `7561764422`（kind=review、decision=pass、head `3419059`、base `01e8890`、evidence `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-review.json`、sha256 `2a96ecb56fad7762e97ccb3eecdd6564a1f37b54ed93bc8f0a3210a08d9b2d90`）；QA `7561765307`（kind=qa、decision=pass、同 head/base、evidence `…-qa.json`、sha256 `60037109129a50cd799e32204be8fd69c85c5583fa175ec03c7d61b178e4c4ee`）；授权 `7561781323`（kind=authorization、decision=approve-merge、head `3419059`、base `01e8890`、`review_comment_id=7561764422`、`qa_comment_id=7561765307`）。三条 `created_at` 为 `18:35:11`/`18:35:13`/`18:35:49`，均早于 `mergedAt`。
- `Get-FileHash -Algorithm SHA256` 两份证据文件 → `2a96ecb56fad7762e97ccb3eecdd6564a1f37b54ed93bc8f0a3210a08d9b2d90` 与 `60037109129a50cd799e32204be8fd69c85c5583fa175ec03c7d61b178e4c4ee`，与两条 attestation 完全一致；两文件相对 `origin/main` 无字节变化（证据目录 diff 为空）。
- 授权评论自洽：对 GitHub 返回的评论正文计算 `sha256(body)` → review `15bf7d34c695af2da06a144f5422fed9272ce49d4ff650e2e3e95984aba41ab1`、QA `7677676ef2e4914ee099ab2538e11c29691b25c5eac783c5af54f2999adbd615`，与授权评论 `review_body_sha256`/`qa_body_sha256` 相同。
- CI：`actions/runs?head_sha=3419059…` → 2 个 run，`48375114341`（pull_request）success、`48375098606`（push）success；`runs/48375114341/jobs` 六项全部 `completed/success`：`portable`、`product`、`windows`、`native (30.0.0, 34ef67e…)`、`native (33.0.3, f2aa9ce…)`、`ci-gate`。`head_sha=852e7d9…` → 1 个 run `48375891326`（push）success。
- README：`git diff origin/main...23e85e7 -- README.md` → 2 增 2 删，仅第 5 行（当前阶段）与第 25 行（P7）。新增文字只写「PR #78 → `852e7d9`」「627 产品测试 + portable + hosted CI 通过」等合并事实；对新增行检索 `已发布|客户可用|客户安装完成|已交付` → 0 命中（唯一出现是本卡 AC-02 自身的禁止性表述与「已发布的 review/QA 结论」）。`isolation_pass` 仍 false、F05 仍 `not_run` 保留；新增整行里的「客户机安装」「不是客户交付物」「客户安装授权前」与 base 同行同文，属整行替换带出的历史措辞，不是新表述。
- `python -B tools/ci/run_checks.py --suite portable`（首轮 review worktree）→ `repository_hygiene: files=1564, frozen_pins=7, passed`、`Ran 36 tests in 0.129s`、`OK`、各 portable validator 全部通过、`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`、exit 0。
- `python -B -m unittest discover -s product/tests -p "test_*.py"`（首轮 review worktree）→ `Ran 627 tests in 69.698s`、`OK (skipped=2)`、exit 0（有 PySide6 字体目录告警，不影响结果）。作者卡内写 0.118s/68.356s，只是耗时差异，项数与结论一致。
- `git diff --check origin/main...23e85e7` → exit 0；新增卡文件以 `。\n` 结尾，无冲突标记。
- 修复轮复核（同日）：`git worktree add --detach "$env:TEMP\yx-merged-docs-review2" aa7e6c3` → `HEAD is now at aa7e6c3 …`；`git diff --name-status 23e85e7..aa7e6c3` → `M README.md`、`M docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS.md`、`M docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`，`--numstat` 为 `2/2`、`3/3`、`1/0`（6 增 5 删）；`git diff --check 23e85e7..aa7e6c3` 与 `git diff --check origin/main...aa7e6c3` → exit 0；`git diff --name-status origin/main...aa7e6c3` 仍只有 README 与两张任务卡（`--stat` 3 files changed, 31 insertions(+), 3 deletions(-)）；复跑 portable → `repository_hygiene: files=1564, frozen_pins=7, passed`、`Ran 36 tests in 0.127s`、`OK`、`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`、exit 0。修复轮只改文档，未重跑 627 项产品测试。
- PR/CI 状态：首轮审查时 tip `23e85e7` 无 PR、`actions/runs?head_sha=23e85e7…` → `total_count=0`；复核轮 tip `aa7e6c3` 已挂在 draft PR #79（`state=OPEN`、`headRefOid=aa7e6c3…`、`baseRefOid=852e7d9…`、`mergeable=MERGEABLE`），其 run `48378807569`（pull_request）与 `48378772610`（push）在本次复核查询时仍为 `in_progress`，未取得结论，本次判定不依赖 hosted CI。

## 逐项验收

- **AC-01（pass）**：`P7-UI-S9-OBS-SOURCE-LIST-01.md` 第 3 行为 `merged`（含 PR #78 → `852e7d9`、2026-12-09 合入、「合并记录」指向）；文末「合并记录（2026-12-09）」写明 PR #78、完整 merge commit `852e7d987f11e2d3904706d0e9176be7acbd8fda`、base `01e889030a99d2a19abb0909c0536c5e46147c9e`、PR head `3419059ea605b5085af04f69aa10ad2536bb8d31`、签收评论 `7561764422`/`7561765307`/`7561781323`、run `48375114341` 与 `48375891326`（另附 `48375098606`），并如实写明仓库无 `merge_preflight` 原文、PR 已 MERGED 无法重跑。`git diff origin/main...aa7e6c3` 逐行确认历史 AC、作者测试、review/QA 段落原文未改（唯一删除是状态行本身；`--numstat` 9/1），追加的「阅读提示」也已核对。上述要素与 GitHub/`git cat-file`/`Get-FileHash` 返回一致。修复轮已把 AC-01 括号措辞改为「除第 3 行状态行替换外只增不改」，见「修复复核与版本」。
- **AC-02（pass）**：README 只有第 5、25 行两处变更，写「OBS 输入源列表（`GetInputList`，不含场景/分组）」与推送时自动建「应用 LUT」滤镜、`PR #78 → 852e7d9`；P7 行的「627 产品测试 + portable + hosted CI 通过」分别有本机 627 tests OK、portable 通过、run `48375114341` 全绿支撑；未新增「已发布/客户可用/客户安装完成/已交付」表述；`isolation_pass` 仍 false、F05 仍 `not_run` 保留。修复轮已去掉「全源」措辞并在本卡 AC-02 指向原 review N-02，见「修复复核与版本」。
- **AC-03（pass）**：`git diff --name-status origin/main...aa7e6c3` 只含 README、原任务卡、本卡（本审查补的 review md/evidence 与 QA 记录属 AC-03 枚举范围，逐步加入）；无 `product/`、`contracts/`、`tools/`、`tests/`、`review/`、证据字节变化；portable 在 `aa7e6c3` 重跑通过、627 项产品测试在 `23e85e7` 通过、`git diff --check` exit 0；卡片未声称 OBS 运行、客户安装、设备、4K60 或 HDR 通过，反而逐条标 not_run。

## 发现

- **阻塞性发现：无（open findings = 0）**。以下 O-01..O-04 是首轮（`23e85e7`）的非阻塞观察，不影响 AC 判定与合并事实，不计入 `open_findings`；作者已在修复轮 `aa7e6c3` 全部修复，关闭情况见「修复复核与版本」。
- **已检查且未发现问题**：PR 状态/合并人/合并时间；merge commit 两个 parent；三条签收评论的 kind/decision/head/base/evidence 路径与哈希；证据文件字节未变；授权评论对 review/QA 正文哈希的引用自洽；三个 run 与六项 job 结论；README 两行的措辞边界；`isolation_pass=false` 与 F05 `not_run` 保留；OBS/设备/4K60/HDR/客户安装未被写成已验证；`merge_preflight` 未被称为仓库内已有原文证据。
- **O-01（Minor，非阻塞；`aa7e6c3` 已关闭）** 位置：本卡第 11 行 AC-01 括号「`git diff` 只增不改」。触发：按字面用「只增」检查该文件。影响：实测 `--numstat` 为 8/1，第 3 行状态行是替换（这是 AC-01 自身要求），严格逐字检查会误判；历史段落事实无误。建议：改为「除状态行外只增不改」。
- **O-02（Minor，非阻塞；`aa7e6c3` 已关闭）** 位置：本卡第 5 行「任务卡仍写 `ready_to_merge`、合并授权 `pending`、PR『待建』」。触发：用 `git show 852e7d9:docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md` 核对合并时状态。影响：base 卡已链 PR #78、「远端CI记录」已写 PR #78 最终 tip，全文无「待建」；该字样只存在于 `492afd0` 版本（`状态：review（…PR 待建…）`），3419059 已回填。问题陈述因此不精确，但不改变任何 AC 结论。建议：改为「状态仍停在 ready_to_merge、授权行 pending」。
- **O-03（Minor，非阻塞；`aa7e6c3` 已关闭）** 位置：原卡第 20 行 `合并/发布授权：pending；不授权合并、发布或客户安装。` 与新状态行 `merged` 并存。触发：读者只看第 3 行与第 20 行。影响：同卡内表述相互矛盾，可能被读成合并未获授权；文末合并记录已写授权评论 `7561781323`（approve-merge），按「追加保留」约定可解释。建议：若再触碰该卡，在该行补「（合并授权见合并记录 `7561781323`；发布/安装仍不授权）」。
- **O-04（Minor，非阻塞；`aa7e6c3` 已关闭）** 位置：README 第 25 行与 AC-02 的「全源列表」措辞。触发：原独立 review 的 N-02 指出 `GetInputList` 只覆盖 inputs、不含 scenes/groups 且口径待负责人确认，该观察仍未销项（本卡第 20 行原样交接）。影响：「全源」可能被读成覆盖场景/分组源。建议：负责人确认口径后统一措辞（例如「输入源全列表」），不改本轮事实记录。

## 修复复核与版本

- 复核版本：修复轮 tip `aa7e6c3d3b9e67a1716f30523d44fb116c31d49f`（base `852e7d9`）；首轮版本 `23e85e7`。增量 `23e85e7..aa7e6c3` 为 3 个文档文件、6 增 5 删，逐行核对只含下列四处修复，无产品/契约/工具/测试/证据字节变化；`git diff origin/main...aa7e6c3 --name-status` 仍只有 `README.md`、`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`、`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS.md`；`git diff --check`（增量与全量）均 exit 0；原卡仍只有第 3 行状态行替换 + 文末追加（AC-01..AC-04、作者测试、review/QA 段落逐字未变）。审查者未修改被审文件、未提交、未推送。

| ID | 修复（`aa7e6c3`） | 复核 | 状态 |
|---|---|---|---|
| O-01 | 本卡 AC-01 改为「除第 3 行状态行替换外只增不改」，并补写原卡第 20 行 pending 的说明指向 | 与 `git diff` 实测一致：`origin/main...aa7e6c3` 下原卡 `--numstat` 为 9/1，删除仅第 3 行；历史段落未改 | 关闭 |
| O-02 | 本卡第 5 行改为「第 3 行状态仍停在 `ready_to_merge`、授权行仍写 `pending`，且没有合并记录」，删除「PR 待建」 | 与 `git show 852e7d9:…` 一致；`aa7e6c3` 三个文档中检索「待建」0 命中 | 关闭 |
| O-03 | 原卡「合并记录」末尾追加「阅读提示」：第 20 行 pending 是合并前原文、合并授权以评论 `7561781323` 为准、发布/客户安装/签名仍不授权 | 原卡第 20 行原文未改；提示与合并记录事实一致，未放宽授权边界，也未新增发布/安装结论 | 关闭 |
| O-04 | README 第 5/25 行与本卡 AC-02 把「全源列表」改为「OBS 输入源列表（`GetInputList`，不含场景/分组）」，AC-02 指向原 review N-02 | 三处「全源」0 命中；`GetInputList` 与实现口径一致；N-02 交接口径保留未销项 | 关闭 |

- 复核附注：README 两行只写口径说明、未引用 N-02 编号（N-02 指针在任务卡 AC-02），属可接受的简洁处理，不构成发现；两行仍无「已发布/客户可用/客户安装完成/已交付」表述，`isolation_pass` 仍 false、F05 仍 `not_run`。增量新增行检索 `实机通过|已验证` → 0 命中；未发现新的夸大：没有把 OBS 实机、设备、4K60、HDR、客户安装写成已验证，也没有把 `merge_preflight` 写成仓库内有原文证据。
- 复核命令与结果：`git diff --name-status 23e85e7..aa7e6c3` → `M README.md`、`M …MERGED-DOCS.md`、`M …OBS-SOURCE-LIST-01.md`；`git diff --numstat 23e85e7..aa7e6c3` → `2/2`、`3/3`、`1/0`；`git diff --check 23e85e7..aa7e6c3` 与 `git diff --check origin/main...aa7e6c3` → exit 0；`python -B tools/ci/run_checks.py --suite portable`（`aa7e6c3` worktree）→ `repository_hygiene: files=1564, frozen_pins=7, passed`、`Ran 36 tests in 0.127s`、`OK`、`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`、exit 0；未重跑 627 项产品测试（修复只改文档）。
- 版本状态：O-01..O-04 全部关闭，`open_findings=0`，无新增发现。
- 随附 `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS-review.json`（decision=pass、open_findings=0、AC-01..AC-03 均 pass）。

## 未检查/未测及原因

- 未启动 OBS、未运行 `tools/run_obs_source_list_case.py`、未连接用户 OBS、未安装、未连设备：本卡为非目标且审查授权不允许。AC-04 相关只做文件级核对（`review/runtime-private/obs-source-list/66113eb7/summary.json`：`status=pass`、`code_commit=492afd0`、`max_diff=204`、`mean_diff=109.9224`、`changed_pixels=57600/57600`、`second_push.created=false`、`config_restored=true`，SHA-256 `3c78fecc411e96df2893665b6751442012b7d406797490fad47d62fc07398833`），未重跑实机，也不把作者实机结论升格为审查者实机通过。
- 未重放 `merge_preflight.py`：PR #78 已 MERGED，`tools/ci/merge_policy.py` 第 89 行要求 `pr['state']=='open'`（否则 `pr_not_open`），重跑只能得到 blocked；仓库内检索不到 PR #78 的 `eligible_for_manual_merge` 原文（`eligible_for_manual_merge` 仅命中代码、测试与历史卡）。本审查改用三条 attestation、评论正文哈希、证据哈希与 CI run 交叉核对，不能独立复现该输出；卡片已如实写明，未把它写成门禁证据。
- 未在客户播出 OBS、真实相机/采集卡、4K60、HDR 显示、安装包/签名/客户安装环境验证；这些在卡内仍为 not_run，本审查不外推。
- 未核对历史 S9/P2 等其他卡的事实与数字（不在本卡 AC 范围）。
- 修复轮 tip `aa7e6c3` 的 hosted CI（PR #79 的 run `48378807569`/`48378772610`）在复核查询时仍 `in_progress`，未核对结论；本次判定只用本机 portable 与 `23e85e7` 上的 627 项产品测试结果，未重跑 627 项（修复只改文档）。
- 未做 UI 视觉走查（docs-only）。
- 审查期间工作树内另有 QA 角色并发写入的未跟踪文件 `docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS-qa.md` 与 `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS-qa.json`；它们不属于被审 tip，本审查未以其内容作为证据。

## 结论

**reviewed（pass）**：`aa7e6c3` 上 AC-01、AC-02、AC-03 均通过，阻塞性发现 0，O-01..O-04 已全部关闭且无新增发现；合并事实（PR #78 MERGED、两个 parent、三条签收评论、证据哈希、run `48375114341`/`48375098606`/`48375891326` 全绿）与 GitHub 返回一致。本结论不代替 QA、合并、发布或安装授权，也不改变 `isolation_pass=false`、F05 `not_run` 或任何产品 Gate。
