# P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS 合并后状态收口

状态：in_progress（docs-only；独立 review / QA 待跑）

- 用户/问题与可观察目标：`P7-UI-S9-OBS-SOURCE-LIST-01` 已由 PR #78 合入 main（`2026-12-09T18:36:26Z`，merge commit `852e7d987f11e2d3904706d0e9176be7acbd8fda`），但任务卡第 3 行状态仍停在 `ready_to_merge`、授权行仍写 `pending`，且没有合并记录；README 的当前阶段与 P7 章节也只记到 PR #76。本任务只把已发生的合并事实写回文档，不改产品代码、冻结契约、证据字节或既有结论。
- 范围与非目标：仅 `README.md`、`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md` 与本卡及其 review/QA md、evidence JSON；非目标：不改 `product/`、`contracts/`、`tools/`、`tests/`、`review/`、既有证据 JSON 字节，不改原卡 AC-01..AC-04 正文与已发布的 review/QA 结论，不启动 OBS、不连接用户 OBS、不安装、不发布、不关闭任何产品 Gate。
- 产品 Gate/授权依据：G0 文档收口。合并事实以 PR #78、merge commit `852e7d9` 与 PR 上的三条 `yx-cwb-gate:v1` 签收评论为准；本任务不推进 P2/P4/P7 Gate，也不改变 `isolation_pass=false` 与 F05 `not_run`。
- 风险G0/G1/G2及理由：G0；纯文档，无运行时行为、无 OBS 写入、无设备或安装动作。
- BA/设计/owner：README 当前阶段/P7 记录与原任务卡的状态行由本任务拥有；原卡的历史 AC、作者测试、review/QA 结论保持原文，只在文末追加「合并记录」段。事实来源：`gh pr view 78`、`git cat-file -p 852e7d9`、PR 评论 `7561764422`/`7561765307`/`7561781323`、Actions run `48375114341`（pull_request，head `3419059`）与 `48375891326`（push，head `852e7d9`）。
- 兼容/回退：不触碰冻结 `contracts/` 与任何证据文件；回退为逆序还原本任务的文档提交。历史记录按追加方式更新，不删除既有结论。
- AC-01：`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md` 状态行为 `merged`，且文末「合并记录」写明 PR #78、完整 merge commit `852e7d987f11e2d3904706d0e9176be7acbd8fda`、base `01e8890`、PR head `3419059`、review/QA/授权签收 comment `7561764422`/`7561765307`/`7561781323`、最终 tip 的 CI run `48375114341` 与合并提交 push run `48375891326`；原卡 AC-01..AC-04、作者测试与 review/QA 段落原文未改（除第 3 行状态行替换外只增不改）；另在原卡该段注明第 20 行 `合并/发布授权：pending` 是合并前原文，合并授权以合并记录里的评论 `7561781323` 为准。验证方法：`git diff origin/main...HEAD -- docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md` 逐行核对。
- AC-02：`README.md` 的当前阶段行与 P7 章节写明 OBS 输入源列表（`GetInputList`，不含场景/分组；口径见原 review N-02）与推送时自动建「应用 LUT」滤镜已合入（PR #78 → `852e7d9`）；不新增“已发布/客户可用/客户安装完成”表述；`isolation_pass` 仍 false、F05 仍 `not_run` 保留。验证方法：diff 只含这两行，并对新增文字检索发布/客户可用类措辞。
- AC-03：`git diff --name-status origin/main...HEAD` 只含 `README.md`、`docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`、本任务卡、本卡的 review/QA md 与 `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS-{review,qa}.json`；`python -B tools/ci/run_checks.py --suite portable` 通过；`python -B -m unittest discover -s product/tests -p "test_*.py"` 通过；不声称 OBS 运行、客户安装、设备、4K60 或 HDR 通过。
- 依赖与待拍板项：无阻塞依赖。合并/发布/安装授权另由负责人给出；本卡只回填已发生的合并事实。
- 分支/Issue/PR：`codex/p7-ui-s9-obs-source-list-merged-docs`；不新建 Issue（合并事实以 PR #78 与 merge commit 为准）。
- 作者测试与原始输出：docs-only；2026-12-09 本机（Windows 11 10.0.26300；Python 3.12.10；git 2.55.0；gh 2.102.0）。`python -B tools/ci/run_checks.py --suite portable` → `repository_hygiene: files=1564, frozen_pins=7, passed`、`Ran 36 tests in 0.118s` `OK`、各 portable validator 全通过、`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`，exit 0。`python -B -m unittest discover -s product/tests -p "test_*.py"` → `Ran 627 tests in 68.356s`、`OK`，exit 0。`git diff --check` → exit 0。未启动 OBS、未连接用户 OBS、未安装、未连设备。
- 独立review记录/版本/结论：pending
- QA记录/版本/结论：pending
- 合并/发布授权：pending；负责人尚未对本收口卡给出合并指令。本卡不构成产品发布、客户安装或任何 Gate 关闭。
- 未验证项与交接：`P7-UI-S9-OBS-SOURCE-LIST-01` 独立 review 的 N-01..N-07 非阻塞观察仍未处理——N-01 卡内证据运行标签（AC-04 引用的 `9836b81b`/`b04810f1` 为 base 运行，实现提交对应 `2a773488`）、N-02 “全部源”只含 inputs 不含 scenes/groups 口径待负责人确认、N-03 创建 LUT 后刷新会丢选中源、N-04 隔离工具配置还原窗口、N-05 剩余测试边界、N-06 `sources[].enabled` 哨兵语义、N-07 `create_filter=False` 下的复用边界。OBS 实际连接用户 OBS、客户在播、真实相机/采集卡、4K60、HDR 显示、安装/签名/回滚仍 not_run；`isolation_pass` 仍 false。
