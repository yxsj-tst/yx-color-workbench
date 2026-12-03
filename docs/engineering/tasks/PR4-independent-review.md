# PR4 review

- 对象commit或patch摘要/原始任务与设计：
  - PR #4 `codex/f05-clean-machine` → `main`。审查 tip：`8b98857c8083471a640027ab5271b38a14da4b95`（`git rev-parse HEAD` 已确认）；base `origin/main` = `9c1ff21eb526d6a631bb7c22bb0802d7cd58b2f5`（`git fetch origin main` 后核对）。
  - diff：`git diff origin/main...HEAD`，102 个文件，+8222/−9，42 个提交。工作区审查时干净（`git status --short` 无输出）。
  - 原始文档：`docs/engineering/review.md`、`docs/engineering/templates/review.md`、`docs/115-pr4-review-checklist.md`、`docs/95` §§5,7、`docs/108`/`110`/`114`、ADR 0007、`docs/113`、`docs/112`、`docs/116`/`117`/`118`、`docs/119` §7、`README.md` 阶段行；另读 `docs/03`、`docs/engineering/tasks/F04|F05|F06.md`、`PR4-author-verification.txt`。
- 执行者/上下文/独立性（self_review或independent）：**independent**。由与作者不同的独立 agent 上下文执行（只读审查，未参与实现，未改产品代码或被审文档，只写本文件）。该 agent 未获得 QA 或合并授权；时间 2026-12-03。
- 检查范围（AC符合性/实现正确性）：
  - 范围：Gate 声明与卫生是否符合现实（`docs/115` 第 1–8 行），不审 F04/F05 原生代码的算法正确性。
  - 已做：
    1. 文件清单：`git diff --name-only origin/main...HEAD`，匹配 `runtime-private|yx_cwb_s1|.dll|.exe|.mp4|.mkv|.mov|.sdk|pem|pfx|key|secret|cred|token|.env|.zip|.bin|.png|.jpg`，0 命中；`git ls-files`、`git ls-tree -r HEAD` 无 `review/runtime-private/`、`product/`；工作区无 `product/` 目录；`contracts/` 无改动。diff 里唯一的 `review/` 文件是 `review/f06-raw-outputs-2026-12-02.txt`（作者披露的文本输出，不是私有运行数据）。
    2. 差异内容扫描：`api key|secret|password|BEGIN PRIVATE|ghp_|stream key|Bearer`，只命中 `tools/ci/repo_checks.py` 的检测正则与 `docs/115` 里的措辞；无真实凭据。
    3. 声明通胀：对 `docs/9*–12*` 做关键词检索（T2 通过/无条件通过/客户安装授权/P2 关闭等），未发现无条件 P4 通过、正式 T2 通过、P2 相机链路关闭或客户安装授权的断言；`docs/95` §5/§7、`docs/116`、`docs/118`、`docs/119` 均有"≠ P2 关闭/≠ 客户安装授权"的限定。
    4. 状态一致性：逐文档对照 P4/P5/P6/P7 状态（见发现）。
    5. 隔离原型标注：`tools/f04_native_preview.cpp` 首部和 `YX_F04_ISOLATED=1` 门禁、`tools/f05_measure_probe.cpp` 首部和 `YX_F05_ISOLATED=1` 门禁、`tools/run_f05_performance.py` 文档串"isolated OBS"均在；未见"客户交付/产品"标注。
    6. PR #4 不含 `product/yx_cwb_s1`（见 1）；本地存在 `codex/p7-s1-binding-command` 分支，未检出核对其内容。
  - 命令（原文摘要）：
    - `python -B -m unittest discover -s tools -p test_preview_frame_model.py -v` → `Ran 15 tests in 0.000s` / `OK`，exit 0（本次审查 tip 8b98857 上重跑；PowerShell 将 unittest 的 stderr 包成 NativeCommandError 提示，不影响结果）。
    - `python -B tools/ci/run_checks.py --suite portable` → 末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`，exit 0（仅本机 portable 套件；不代表远端 CI、windows、native）。
    - `git diff --check origin/main...HEAD` → 166 条 `trailing whitespace` / `new blank line at EOF` 警告（见发现 F-6）。
- 发现：严重度、文件行、复现条件、影响、证据、修复建议

  **无私有文件、无 Gate 通胀类阻断发现。** 有 3 项"已签文档内部/相互不一致"，按本任务规则（任何不一致 → `changes_requested`）列为阻断；均为文档修正，不需改代码或证据。

  | ID | 严重度 | 位置 | 触发/证据 | 影响 | 修复建议 |
  |---|---|---|---|---|---|
  | F-1 | **阻断（文档不一致）** | `docs/95-f06-consolidated-signoff.md` 第 3 行、§2 F05 行（第 39 行）、§3、§5 首段、§7 | 第 3 行写"**本文件不构成 P4 通过**：18 项正式状态仍是 `planned`，签收栏留空"；§2 与 §5 写"F05 限定结论待 F06 签收""待 F06 签收，不代表签收已完成"；§7 却已有 Dane 2026-12-03 的"有条件通过"签字。§7 引言还写"不批准 P5–P7 产品编码"，而 `docs/119` 同日已批准 P7。 | 读者只看文档开头会得出"P4 未签收"，看 §7 会得出"P4 有条件通过"。F06 的结论归属模糊，且与 README / `docs/03` 阶段行冲突。不是通胀（未宣称无条件或 T2 通过），是已签文档没有更新措辞。 | 以追加更新的方式（不改历史证据正文）在文档开头加一段"2026-12-03 签收后状态"，说明第 3 行、§2、§3、§5 的"待签收/留空/18 planned"是签收前历史，现以 §7 为准；注明 §7 的"不批准 P5–P7"是签收当日范围，已被 `docs/119` 取代。18/18 `planned` 是正式命令用例状态，若仍成立须在 §3 说明签收后含义。 |
  | F-2 | **阻断（文档不一致）** | `docs/110-p5-workbench-specification.md` §0 状态表（"P5 Gate 未通过（待走查）"、"P7 未批准"）；`docs/116-p6-engineering-and-delivery-specification.md` §0 状态表（"P7 未批准"）；`docs/03-planning-gates.md` 追加段"P5 Gate 仍待走查签收；P6/P7 未开始""Gate 签收栏空；P7 未开始" | 同一文件 §11/§10 已签收，§0 仍是签收前措辞；`docs/03` 为按时间追加的日志，末段才是现状。 | `docs/115` 第 7 行"P5/P6/P7 文档状态与 tip 一致"的作者结论不成立：110 §0、116 §0 与自身签收栏及 README 冲突。`docs/03` 的追加日志是历史，可保留，但需要有明确"以最后一段为准"的提示。 | 把 110 §0、116 §0 的状态行更新为签收后状态（P5 有条件通过；P7 已批准 2026-12-03），或在表上注明"签收前快照"。`docs/03` 顶部或表格后加一行"当前状态以表格为准，下列更新为时间序历史"。 |
  | F-3 | **阻断（文档不一致）** | `docs/engineering/tasks/F04.md` 第 7 行"P4 整体未通过"；`F05.md` 第 17 行"P4 未通过，F05 不自动推进 P5–P7"；`F06.md` 第 7 行"P4 未签收"、AC-05"签收栏留空" | 任务卡未随 `docs/95` §7 更新。卡片同时仍记录独立 review/QA = pending（F05、F06、F04），这一点准确。 | 任务卡与 `docs/95` §7 冲突；同时容易被误读为"独立 review/QA 已完成"或"P4 仍未签"。 | 在卡片里追加一行：负责人 2026-12-03 有条件签收（docs/95 §7）；独立 review/QA 对 tip 仍 pending（本文件只覆盖 PR #4 文档/卫生，见"未检查"）。保留原有 pending 状态。 |
  | F-4 | 低 | `docs/108-p5-mvp-vs-jyys-diff.md` §5 最后两个复选框 | "仍不宣称 P2 真机链路已关闭"与"P5 Gate 走查后负责人签收"仍是 `[ ]`，而 P5 已在 `docs/110` §11 签收。 | 退出条件表过期，无通胀。 | 勾选并加日期/链接，或注明"见 docs/110 §11"。 |
  | F-5 | 低 | `docs/115-pr4-review-checklist.md` | ① 基准 tip 写 `0cdaddf`（当前 HEAD `8b98857`，差异仅 README、115、author-verification 三个文件，确认不改 Gate 结论）；② 第 1 行证据"docs/95/108 仍写有条件"，但 108 并不写 P4 有条件，95 的开头与 §7 互相矛盾（见 F-1）；③ 第 7 行"通过"证据与 F-2 不符；④ `PR4-author-verification.txt` 记 `file_count=101`，现为 102（含该文件本身，属预期）。 | 作者核对表中第 1、7 行的"通过"证据不充分。 | 修完 F-1/F-2 后更新作者核对列与 tip；证据只引用实际包含该论述的段落。 |
  | F-6 | 低 | `git diff --check origin/main...HEAD` 共 166 条空白警告，涉及 `README.md`（EOF 空行）、`docs/108–119`、`docs/93`、`docs/95`、`docs/engineering/tasks/F04–F06.md`、若干 `tools/*.cpp\|py\|ps1` | 多数是 Markdown 行末两个空格（强制换行）；`README.md:161` 为 EOF 空行。`docs/engineering/testing.md` 将 `git diff --check` 列为本地检查，作者记录里未见该命令的结果。 | 若合并门槛采用 `git diff --check`，将失败；CI portable 套件本地通过，说明 CI 未检查此项。 | 作者决定：清理，或在 `.gitattributes`/验证记录里声明 Markdown 行末空格为有意；`README.md` 删掉末尾空行。 |
  | F-7 | 信息 | `README.md` 阶段行、`.github/CODEOWNERS`、README 末段 | ① 阶段行旧文"已有隔离实验代码，尚未进入正式产品实现"被删，现 README 对 F04/F05 为隔离原型的表述仅在"GitHub 与本地验证边界"一节（"隔离原型源码"）和代码文件首部；② README 称远程为 `1997deng-alt/yx-color-workbench`，实际 `origin` 为 `yxsj-tst/yx-color-workbench`，CODEOWNERS 路由到 `@1997deng-alt`（该行在 main 上是否已存在未核对）。 | 不影响 Gate 判断；负责人确认仓库归属即可。 | 建议阶段行补一句"F04/F05 为隔离原型，非客户交付物"；核对远程与 CODEOWNERS 的所有者。 |

  已检查且无发现的项：
  - `docs/95` §5 对 F05 的限定：明确 `final8` 33/B 0.1307% 超线、正式 T2 未验证/未通过，W1b 只接受"限定带入审查"。
  - `docs/114`/`docs/110` §11：P5 为"有条件通过"，无真实 OBS，F→P6；与 README 一致。
  - `docs/116` §11、`docs/117` accepted、`docs/118`：P6 通过，D1–D5 与正文一致；明确不授权客户安装、P7。
  - `docs/119` §7、README、`docs/03` 末段：P7"批准实现"，客户安装另授权，P2 真机未关，受限 SDR 表述；R4 注明 PR #4 先合文档收口。
  - ADR 0007 与 `docs/113`：ADR accepted（候选 A），113 为草案且声明不强制；显示旧 display 数字不得继承为产品承诺，一致。
  - `docs/112`：明确"未 commit/push/merge"；分支快照为当日记录。
- 修复复核与版本：
  - 本次是首次审查，tip `8b98857c8083471a640027ab5271b38a14da4b95`，无修复可复核。作者修复 F-1/F-2/F-3 后，须在新 tip 上重核受影响文档，并确认本结论是否仍适用；`docs/` 与证据历史按追加方式更新，不改写原始证据字节/哈希。
- 未检查/未测及原因：
  - 未运行 `python -B tools/ci/merge_preflight.py --pr 4`：任务限定只读且不涉合并流程，按作者记录其为 `blocked`（缺 review/QA/authorization 签收）；本文件落库后仍需负责人签收才会改变，我不代替。
  - 未检查 F04/F05 原生代码正确性、F05 数值复算、`final8` 等证据 run 与二进制哈希：证据在 Git 忽略的 `review/runtime-private/`，本次审查不接触；未启动 OBS，无实机/GPU 结论。
  - 未核对 PR #5/`codex/p7-s1-binding-command` 内容；只确认 PR #4 的 diff 不含 `product/`。
  - 未重跑远端 CI（`windows`、`native` 套件）；未核对 GitHub 上 PR #4 的实际状态与 CI 结果。
  - P4 已由负责人有条件签收，但 F04/F05/F06 任务卡记录的独立 review/QA 对当前版本仍为 pending；本文件只覆盖 PR #4 的 Gate 声明与卫生，**不是**对 F04/F05 实现的完整独立 review，更不是 QA。
- 结论：**changes_requested**
  - 原因：F-1/F-2/F-3 为已签文档之间的状态不一致（按任务规则列阻断）。没有私有文件入库、没有无条件 P4/T2 通过、没有 P2 关闭或客户安装授权、没有 `product/yx_cwb_s1`。
  - 作者仅做文档追加修正后，可重审并预期转 `reviewed`（范围限于清单 1–5、7 与卫生）。
  - 不代替 QA、负责人结构化签收或合并授权。

---

## docs/115 检查项对照

| # | 检查 | 结果 | 证据 |
|---|---|---|---|
| 1 | 是否宣称 P4 无条件通过 / T2 正式通过 | **pass** | 关键词检索无此类断言；`docs/95` §5/§7、README、`docs/03` 均写"有条件/W1b/正式 T2 未验证通过"。注意 `docs/95` 开头措辞过期（F-1），不影响本项结论。 |
| 2 | 是否宣称 P2 真机关闭或客户安装 | **pass** | README 阶段行"客户安装另授权；P2 真机未关"；`docs/95` §5.3、`docs/116` §0/§11、`docs/119` 头部与 §1.3 一致。 |
| 3 | `review/runtime-private/` 是否进入 diff | **pass** | `git diff --name-only origin/main...HEAD` 与 `git ls-files` 均 0 命中；`.gitignore` 有该条目；唯一 `review/` 文件为 `review/f06-raw-outputs-2026-12-02.txt`。 |
| 4 | 客户/私有素材是否入库 | **pass** | 文件名无 key/pem/pfx/secret/.dll/.exe/媒体文件；内容扫描无真实凭据；无二进制文件（`numstat` 无 `-`）。限：启发式扫描，非完整敏感信息审计。 |
| 5 | F04/F05 代码与 docs 是否同属隔离原型 | **pass**（附 F-7 提示） | `f04_native_preview.cpp`、`f05_measure_probe.cpp` 首部标"Isolated prototype"并受 `YX_F0x_ISOLATED=1` 门禁；diff 无 `product/`；README 阶段行不再写该句（信息项）。 |
| 6 | ENG merge-preflight 是否被跳过 | **not_run** | 本次未运行；作者记录 `status=blocked`，blockers=review/qa/authorization attestation missing，`merge_executed=false`（`PR4-author-verification.txt`，基于旧 tip 0cdaddf）。这是预期未满足状态，不是通过。 |
| 7 | P5/P6/P7 文档状态是否与 tip 一致 | **fail** | README、`docs/03` 末段、`docs/110` §11、`docs/116` §11、`docs/119` §7 一致；但 `docs/110` §0、`docs/116` §0 停留在签收前状态，`docs/95` 头部/§2/§3/§5 与 §7 矛盾，F04/F05/F06 任务卡未更新（F-1/F-2/F-3）。 |
| 8 | 单测 `test_preview_frame_model.py` | **pass** | 审查 tip 8b98857 重跑：`Ran 15 tests in 0.000s` / `OK`，exit 0。 |

---

## 修复复核

- 复核对象：tip `0879472743295fc38acd532da5163f6b9434073a`（`docs(pr4): fix Gate status inconsistencies from independent review`，`git rev-parse HEAD` 已确认）；上一轮审查 tip 为 `8b98857c8083471a640027ab5271b38a14da4b95`。复核 diff：`git diff 8b98857 HEAD`，仅 `README.md`、`docs/03`、`docs/95`、`docs/108`、`docs/110`、`docs/115`、`docs/116`、`docs/engineering/tasks/F04|F05|F06.md`、本文件，无代码/证据/contracts 变更。
- 独立性：与首轮相同，独立 agent 上下文，只读复核，只追加本节；不是 QA，不是合并授权。时间 2026-12-03。

### 阻断项复核

| ID | 复核结果 | 证据（tip 0879472） |
|---|---|---|
| F-1 `docs/95` 状态横幅 vs §7 | **pass** | 文档开头新增"2026-12-03 签收后状态（以 §7 为准）"：P4/F01–F05 已由 Dane 有条件签收（W1b；正式 T2 未验证通过；≠ P2 关闭、≠ 客户安装）；说明原第 3 行"不构成 P4 通过/签收栏留空"和 §2/§3/§5"待 F06 签收"为签收前历史；说明 §7"不批准 P5–P7"是当日范围，已被 `docs/119` §7 取代；说明 18 项正式命令用例仍记 `planned`。原第 3 行保留并标"（历史措辞）"，未改写证据。§7 签收栏、§5 的 F05 限定（`final8` 33/B 0.1307% 超线）未被放宽。仍存的"待 F06 签收"措辞已被横幅明确定性为历史，不再误导。 |
| F-2 `docs/110` §0 / `docs/116` §0（及 `docs/03`） | **pass** | `docs/110` §0：P5 Gate=2026-12-03 有条件通过（§11；路径 α；docs/114；无真实 OBS；F→P6），P7=2026-12-03 批准（docs/119 §7；客户安装另授权）；头段改为"P7 产品编码已另由 docs/119 批准"。`docs/116` §0：P7=2026-12-03 批准（客户安装另授权）；头段说明 P6 签收当日"不批准 P7"为当时范围。`docs/03` 表前新增"当前状态以本表为准；下列「更新」各节按时间追加，保留历史措辞"，历史追加段未改写。 |
| F-3 `F04.md` / `F05.md` / `F06.md` | **pass** | 三卡原"P4 整体未通过 / P4 未通过 / P4 未签收"措辞已删除；各追加 2026-12-03 说明：负责人已有条件签收（docs/95 §7），F05 仍注明正式 T2 未验证通过；三卡均写明独立 review/QA 对当前 tip 仍 pending（PR #4 文档卫生审查不代替）。F06 AC-05 标"（历史）"并指向 §7。 |

### 相关低项复核

| ID | 复核结果 | 说明 |
|---|---|---|
| F-4 `docs/108` §5 复选框 | **pass** | 两个复选框已勾选并附依据（`docs/119` §1.3；`docs/110` §11、`docs/114`；2026-12-03）。 |
| F-5 `docs/115` | **partial** | 基准 tip 文字改为"曾对 0cdaddf/8b98857 检查；首轮独立审查判 changes_requested；须在新 tip 重审"，第 7 行改为"独立审查曾 fail…待重审"，未再夸大。第 1 行证据仍引用"docs/95/108 仍写有条件"（108 并无此论述），属低项，不影响结论。 |
| F-6 空白警告 | **未修（低，作者可不修）** | `git diff --check origin/main...HEAD` 仍 166 条（多为 Markdown 行末双空格），`README.md:161` EOF 空行仍在。本轮未要求阻断；如合并门槛采用 `git diff --check`，需作者处理或书面声明。 |
| F-7 README 隔离原型/远程 | **pass** | 阶段行补"F04/F05 等仍是隔离原型证据，不是客户交付物"；远程改为 `yxsj-tst/yx-color-workbench` 并说明 CODEOWNERS 路由 `@1997deng-alt`（与 `git remote -v` 一致）；"不代表 P4 已通过"改为"P4 为有条件通过，不等于无条件产品发布"。CODEOWNERS 所有者是否应改为 yxsj-tst，仍由负责人确认。 |

### 新发现的残余项（低，不阻断）

- R-1：`F06.md` 第 3 行状态头仍写"…第三次独立审查、QA 与负责人逐包及 P4 签字均未完成"；其下的 2026-12-03 追加说明已写明 §7 已签，但状态头本身对"P4 签字"过期。`F05.md` 状态头"待 F06 审查/签收"同理。建议各改半句（"P4 有条件签字已于 2026-12-03 完成；独立 review/QA 未完成"）。它低估而非夸大进度，不构成 Gate 通胀。

### 复跑

- 文件清单：`git diff --name-only origin/main...HEAD` 共 103 个文件（上轮 102 + 本文件），对 `runtime-private|yx_cwb_s1|^product/` 0 命中；`contracts/` 无改动。
- `python -B -m unittest discover -s tools -p test_preview_frame_model.py` → `Ran 15 tests in 0.000s` / `OK`。
- `python -B tools/ci/run_checks.py --suite portable` → `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`，exit 0（仅本机 portable；不是远端 CI）。
- 未运行 `merge_preflight`（原因同上）；未核对远端 CI、F04/F05 原生代码、私有证据。

### 修订后的结论：**reviewed**

- 范围：`docs/115` 清单 1–5、7 与卫生（无私有文件、无 `product/yx_cwb_s1`、无 contracts 变更、无 Gate 通胀、P4–P7 状态在 README、`docs/03`、`docs/95`、`docs/110`、`docs/116`、`docs/119` 和三张任务卡之间一致）。F-1/F-2/F-3 全部 pass；无阻断。残余仅 F-5 部分项、F-6、R-1 三条低项。
- 仅针对 tip `0879472743295fc38acd532da5163f6b9434073a`；之后任何新提交须重新确认本结论是否仍适用。
- **仍不替代 QA、负责人结构化签收或合并授权。** `merge_preflight` 仍会因缺 QA 与授权签收而 `blocked`，这是预期状态；F04/F05/F06 实现的独立 review/QA 对当前版本仍 pending，本文件不覆盖。
