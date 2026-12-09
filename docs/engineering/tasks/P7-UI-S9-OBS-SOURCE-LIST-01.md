# P7-UI-S9-OBS-SOURCE-LIST-01 OBS 源列表与自动 LUT 滤镜

状态：merged（PR #78 → merge commit `852e7d9`；2026-12-09 合入 main；合并前的 review/QA/授权签收与 CI 记录见本卡末尾「合并记录」）

- 用户/问题与可观察目标：试用版“连接 / 刷新 OBS”只列带 OBS 内置「应用 LUT」（`clut_filter`）的源；案例机 OBS 的 6 个源没有该滤镜（源上只有 `yx_grade_filter`、JYYS 桥接或无色校正），界面因此显示 0 个目标，看起来像没连上。目标：列出 OBS 里全部源；推送时若源没有 `clut_filter`，自动创建一个再写入 LUT；已有滤镜时沿用，不重复创建。
- 范围与非目标：`product/yx_cwb_ui/obs_push.py`（probe 增加 `sources`、push 支持自动建滤镜）、`product/yx_cwb_ui/grade_preview.py`（目标下拉/状态/选中保存）、对应测试；隔离便携 OBS 30 实测。非目标：不驱动 `yx_grade_filter`/JYYS 桥接滤镜；不改冻结 `contracts/`；不改颜色数学；不做客户安装或签名。
- 产品 Gate/授权依据：负责人 2026-12-09 明确选择“列全部源 + 推送时自动加 LUT 滤镜”；本任务只改 OBS 连接与滤镜创建路径，不推进 P2/P4/P7 产品 Gate。
- 风险G0/G1/G2及理由：G2（写 OBS 场景：创建滤镜、改滤镜设置）。缓解：只在负责人选中的源上操作；已有 `clut_filter` 优先复用；新建名称冲突加序号；失败保持原状态并显示原因；隔离便携 OBS 验证，不在客户/在播 OBS 上自动测试。
- BA/设计/owner：`probe_obs` 返回 `sources`（源名、kind、已有 LUT 滤镜、启用状态）并保留 `targets`；`push_lut_to_obs(create_filter=True)` 在指定源无 `clut_filter` 时用 `CreateSourceFilter(filterKind="clut_filter", filterSettings={image_path, clut_amount:1.0})` 新建；UI 目标下拉写 `源 / 滤镜` 或 `源 · 推送时新建「应用 LUT」`；选中项持久化 source/filter（filter 可为空）。
- 兼容/回退：未指定 `source_name` 的旧调用保持“只找现有 `clut_filter`、绝不新建”；`probe_obs` 的 `targets` 字段保留；无 UI 时可传 `create_filter=False` 恢复旧行为。回退为还原这两个源文件。
- AC-01：`probe_obs` 返回全部源（含无 LUT 的源），每个源带 `filter`（无则空串）和 `enabled`；`targets` 仍只含已有 `clut_filter` 的源，旧消费方不受影响。
- AC-02：指定源且无 `clut_filter` 时，推送自动创建 `clut_filter` 并写入 `image_path`/`clut_amount=1.0`，返回 `created=true`；第二次推送复用同一滤镜，不再新建；同名非 LUT 滤镜存在时新名称加序号。
- AC-03：UI 目标下拉列出全部源，无 LUT 的项显示“推送时新建「应用 LUT」”，状态栏显示源数与已有 LUT 数；未指定源或 `create_filter=False` 时保持旧错误，不写 OBS。
- AC-04：隔离便携 OBS 30 实测：对无滤镜源推送会自动建滤镜并改变画面；`targets` 可查到该滤镜；推送后 `global.ini` 还原、OBS 退出。
- 分支/Issue/PR：`codex/p7-ui-s9-obs-source-list`；PR [#78](https://github.com/yxsj-tst/yx-color-workbench/pull/78)；不新建 Issue。
- 作者测试与原始输出：产品测试 `python -B -m unittest discover -s product/tests -p "test_*.py"` → 627 tests OK（含新增 9 项源列表/自动建滤镜/失败响应用例）；定向 `test_ui_obs_push` + `test_ui_grade_preview` → 67 tests OK；portable 通过。隔离便携 OBS 30.0.0 实机（`tools/run_obs_source_list_case.py`，tip `492afd0`，运行 `66113eb7`，其 `code_commit=492afd0`）→ `status=pass`：对无滤镜图像源首次推送 `created=true`、新建 `YX 调色 LUT`（`clut_filter`，`image_path`/`clut_amount=1.0`），截图前后 `max_diff=204`、`mean_diff=109.9224`、57600/57600 像素变化；第二次推送 `created=false`（复用）；`targets` 可查到该滤镜；`global.ini` 已还原；摘要 `review/runtime-private/obs-source-list/66113eb7/summary.json`。运行中的用户 OBS（30.1.2，4455）全程未连接、未修改。独立 review 提出的 F-01（失败响应未检查）与 F-02（指定滤镜不存在时重复新建）已在 `492afd0` 修复并补测试。
- 独立review记录/版本/结论：reviewed（`P7-UI-S9-OBS-SOURCE-LIST-01-independent-review.md`；evidence `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-review.json`；context `dsh-review.p7-ui-s9-obs-source-list.r1`；审查 tip `492afd0`；首轮 F-01/F-02 已修复并复核；open_findings=0）。
- QA记录/版本/结论：pass（`P7-UI-S9-OBS-SOURCE-LIST-01-qa.md`；evidence `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-qa.json`；context `dsh-qa.p7-ui-s9-obs-source-list.r1`；QA tip `492afd0`；627 tests OK、portable pass、隔离 OBS pass；open_findings=0）。
- 远端CI记录：PR #78 最终 tip 的 pull_request 运行；合并前以 `tools/ci/merge_preflight.py` 的 `CI_run_id` 与 required jobs success 为准。
- 合并/发布授权：pending；不授权合并、发布或客户安装。
- 未验证项与交接：未在客户播出的 OBS 上运行；`yx_grade_filter`/JYYS 桥接滤镜不驱动；真实相机、采集卡、4K60、HDR 与客户安装仍 not_run。

## 合并记录（2026-12-09）

- PR [#78](https://github.com/yxsj-tst/yx-color-workbench/pull/78) → merge commit `852e7d987f11e2d3904706d0e9176be7acbd8fda`（简称 `852e7d9`），由负责人账号 `1997deng-alt` 于 `2026-12-09T18:36:26Z` 合并；merge commit 的两个 parent 为 base `01e889030a99d2a19abb0909c0536c5e46147c9e` 与 PR head `3419059ea605b5085af04f69aa10ad2536bb8d31`（即 `3419059`，含本卡与两份 review/QA 记录）。
- 签收（PR 评论，均为 `<!-- yx-cwb-gate:v1 -->` 结构）：review `7561764422`（context `dsh-review.p7-ui-s9-obs-source-list.r1`，decision=pass，evidence `P7-UI-S9-OBS-SOURCE-LIST-01-review.json`，SHA-256 `2a96ecb56fad7762e97ccb3eecdd6564a1f37b54ed93bc8f0a3210a08d9b2d90`）；QA `7561765307`（context `dsh-qa.p7-ui-s9-obs-source-list.r1`，decision=pass，evidence `P7-UI-S9-OBS-SOURCE-LIST-01-qa.json`，SHA-256 `60037109129a50cd799e32204be8fd69c85c5583fa175ec03c7d61b178e4c4ee`）；合并授权 `7561781323`（decision=approve-merge，绑定 head `3419059` 与 base `01e8890`，引用上述两条签收 ID）。
- 远端 CI：最终 tip `3419059` 的 pull_request run `48375114341` success（portable / product / windows / native(30.0.0) / native(33.0.3) / ci-gate 六项）；同 tip push run `48375098606` success；合并提交 `852e7d9` 的 push run `48375891326` success。仓库内没有保存 `merge_preflight` 的 `eligible_for_manual_merge` 原文；本收口只读核对上述 PR 状态、评论与 run（PR 已 MERGED，工具要求 open 状态，无法重跑），不把该结论写成新的门禁证据。
- 结论边界：AC-04 的隔离 OBS 30.0.0 证据沿用作者运行（`review/runtime-private/obs-source-list/66113eb7/summary.json`，`code_commit=492afd0`）；独立 review 的 N-01..N-07 非阻塞观察、`isolation_pass=false` 与 F05 `not_run` 原样保留，交接项转入 `P7-UI-S9-OBS-SOURCE-LIST-01-MERGED-DOCS`。
- 阅读提示：本卡第 20 行「合并/发布授权：pending」是合并前的原文，按「历史记录追加保留」约定不改；合并授权以本段授权评论 `7561781323` 为准，发布、客户安装与签名仍不授权。
