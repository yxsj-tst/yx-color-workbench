# P7-UI-S9-OBS-SOURCE-LIST-01 review

- 对象commit或patch摘要/原始任务与设计：本次审查 tip `492afd08d58cc7359d092322c4ddeee0d2d78291`（短号 `492afd0`），base 为 `origin/main` = `01e889030a99d2a19abb0909c0536c5e46147c9e`；PR #78（OPEN，head=tip，base=origin/main）。权威任务卡 `docs/engineering/tasks/P7-UI-S9-OBS-SOURCE-LIST-01.md`，验收条件 AC-01..AC-04。tip 由三段组成：`870251d`（列全部源/自动建 LUT 滤镜）、`bfb65e1`（隔离工具端口占用失败关闭）、`492afd0`（首轮审查 F-01/F-02 修复）。`git diff --stat origin/main...HEAD` 为 6 个文件、768 insertions/37 deletions；不含 `contracts/`。
- 执行者/上下文/独立性（self_review或independent）：implementation `codex-author.p7-ui-s9-obs-source-list`；审查 `dsh-review.p7-ui-s9-obs-source-list.r1`；independent。审查者未参与实现，未修改被审文件，在独立干净 detached worktree（`C:\Users\Administrator\AppData\Local\Temp\yx-obs-review`）读取原任务、AC、逐文件 diff 和两轮代码。
- 检查范围（AC符合性/实现正确性）：AC-01..AC-04；`probe_obs` 的 `sources`/`targets` 语义与旧消费方兼容；`push_lut_to_obs` 的 `CreateSourceFilter` 参数、已有滤镜复用、重名后缀、`create_filter=False` 回退、未指定 `source_name` 不新建、失败/异常路径；UI 标签、状态栏计数、空 `filter` 持久化、自动推送与错误提示；隔离工具的端口/配置/进程边界；测试质量；`git diff --check`；精确 tip 的远端 CI。作者隔离 OBS 证据只做文件级核对，未由审查者重跑（见“未检查/未测及原因”）。

## 本机验证记录（2026-12-09）

- `git diff --check origin/main...HEAD` → exit 0；工作树仅新增本审查的 md 与 evidence JSON（均未跟踪），未修改被审文件。
- `python -B -m unittest product.tests.test_ui_obs_push` → **22 tests OK**；`product.tests.test_ui_obs_push product.tests.test_ui_grade_preview` → **67 tests OK**（2.4s）。
- 全量产品测试 `python -B -m unittest discover -s product/tests -p "test_*.py"` → **627 tests OK（skipped=2）**（137.7s），含新增的 3 条失败/回退用例。
- `python -B tools/ci/run_checks.py --suite portable` → `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
- PR #78 用 GitHub API 核对：`state=OPEN`、`headRefOid=492afd0…`、`baseRefOid=01e8890…`、`mergeable=MERGEABLE`。pull_request run `48373915265`（head `492afd0`）`conclusion=success`，`portable`、`product`、`windows`、`native (30.0.0)`、`native (33.0.3)`、`ci-gate` 六个 job 全部 success；push run `48373897075` 同为 success。
- 隔离证据文件级核对（`review/runtime-private/`，gitignored）：`9836b81b`、`b04810f1` 均 `status=pass`、`config_restored=true`，但摘要 `code_commit=01e8890`（base）；另有 `2a773488` 同为 pass，`code_commit=870251d`（实现提交）。三份摘要都记录首次 `created=true`、新建 `YX 调色 LUT`、`filters_after` 含 `image_path`/`clut_amount=1.0`、第二次 `created=false`、`targets_after` 可查到该滤镜；未由审查者重跑。
- 隔离工具 busy-port 失败关闭实测（`bfb65e1` 引入，`492afd0` 未改该文件）：在 `127.0.0.1:4466` 持有一个监听后运行 `tools/run_obs_source_list_case.py --port 4466`，输出 `port 4466 already in use; refusing to start`、exit 1，且未在干净 worktree 创建 `review/runtime-private`，即失败发生在任何配置写入之前。
- UI 空 `filter` 持久化实测（临时 INI）：选中无 LUT 的源 `B` 后保存为 `obs/source=B`、`obs/filter=""`，新实例恢复 `currentData=("B","")`，通过。
- 首轮发现复现与复核（脚本化 socket，不改仓库文件）：首轮在 `bfb65e1` 复现 F-01（失败 `requestStatus` 仍返回 `created=true`）和 F-02（已有 LUT 但指定名不存在时再发 `CreateSourceFilter`）；`492afd0` 上 F-01 已在 `_Session.request` 检查 `requestStatus.result=false` 并抛 `ObsPushError`，F-02 已回退 `choose_filter(filters, None)` 复用现有 LUT，三条新用例覆盖并通过。

## 逐项验收

- **AC-01（pass）**：`probe_obs` 对 `GetInputList` 的每个输入追加 `sources` 项（`source`/`kind`/`filter`/`enabled`），无 LUT 时 `filter=""`、`enabled=False`；`targets` 仍逐条保留所有 `clut_filter`，旧消费方（`tools/run_obs_lut_gpu_case.py` 只读 `probe["targets"]`，`list_lut_targets` 未改）不受影响；UI 对没有 `sources` 的旧结果还保留 `targets` 回退。源码见 `obs_push.py:173-224`。
- **AC-02（pass）**：指定源无 `clut_filter` 时，`CreateSourceFilter` 使用 `sourceName`、`filterName`（默认 `YX 调色 LUT`）、`filterKind="clut_filter"`、`filterSettings={"image_path": <cube>, "clut_amount": 1.0}`；测试断言了完整请求体与 `created=true`；第二次推送走 `choose_filter` 复用；同名非 LUT 滤镜时名称为 `YX 调色 LUT 2`；`create_filter=False` 在无可用 LUT 时恢复旧错误；未指定 `source_name` 不走创建分支；指定 `filter_name` 不存在但源上已有其它 `clut_filter` 时复用现有滤镜（`492afd0` 修复），不再创建第二个。
- **AC-03（pass）**：无 LUT 的项显示 `源 · 推送时新建「应用 LUT」`，有 LUT 的项显示 `源 / 滤镜`；`obs_status` 显示 `N 个源（M 个已有 LUT）`，`status` 显示 `找到 N 个 OBS 源（M 个已有 LUT 滤镜）`；空 `filter` 持久化可用（实测）；自动推送 `_auto_push_now` 把空 `filter` 传给 `push_lut_to_obs`，默认 `create_filter=True` 会创建；未指定源时仍提示“先刷新并选择一个 OBS 源”。非阻塞的“创建后刷新选中项”问题见 N-03。
- **AC-04（pass，基于作者隔离证据；审查者未重跑）**：`2a773488` 摘要对应实现提交 `870251d`，记录 OBS 30.0.0/obs-websocket 5.3.3、无滤镜图像源首次推送 `created=true`、新建 `YX 调色 LUT`、截图像素 `max_diff=204`、`changed_pixels=57600/57600`、第二次 `created=false`、`targets_after` 可查到该滤镜、`config_restored=true`。`bfb65e1` 只改隔离工具，`492afd0` 的客户端修复不改变正常创建路径的请求内容（成功响应 `requestStatus.result=true` 现在被显式确认）；但 tip `492afd0` 自身没有新的 OBS 运行。本审查不把该证据表述为审查者独立实机通过，也不涉及客户 OBS 或安装。

## 首轮发现与修复复核

| ID | 首轮严重度 | 位置（`bfb65e1`） | 问题 | 复核（`492afd0`） |
|---|---|---|---|---|
| F-01 | Major（must-fix） | `obs_push.py` 原 `_Session.request` 只看 op 7 的 requestId、不检查 `requestStatus.result`；op 9 被误当失败分支；创建后直接返回 `created=true`；UI `_on_obs_push_done` 显示成功 | obs-websocket v5 的失败响应是 op 7 + `requestStatus.result=false`（不是 op 9）；`GetSourceFilterList` 失败被当空列表、`CreateSourceFilter` 失败被忽略时，仍返回 `created=true`，UI 显示“已推送 LUT（新建滤镜）”，实际未写入；违反任务卡“失败保持原状态并显示原因”。 | **已关闭**。`_Session.request`（`obs_push.py:58-82`）现在对 op 9 仅跳过；对匹配的 op 7 检查 `requestStatus.result is False`，以 comment/code 抛 `ObsPushError`。新增 `test_failed_create_filter_response_raises`（`test_ui_obs_push.py:215`）、`test_failed_filter_list_response_raises`（`:233`）均通过；`FakeWs` 增加失败响应构造（`:25`）。 |
| F-02 | Major（must-fix） | `obs_push.py:307-318` 原逻辑：`choose_filter(filters, filter_name)` 返回 None 时未检查源上是否已有其它 `clut_filter`，直接走创建 | 源上已有 LUT、但调用方 `filter_name` 不匹配（UI 刷新后、推送前在 OBS 重命名/删除该滤镜）时，会再建一个 `clut_filter`，可能形成两个串联 LUT；与任务卡“指定源无 clut_filter 时新建”“已有滤镜时沿用，不重复创建”不符。 | **已关闭**。`obs_push.py:316-321` 在指定名不存在时先回退 `choose_filter(filters, None)` 复用源上已有 LUT；新增 `test_existing_lut_is_reused_when_named_filter_is_gone`（`test_ui_obs_push.py:248`）断言 `created=false`、返回现有滤镜且不发送 `CreateSourceFilter`，通过。 |

首轮结论为 changes_requested；`492afd0` 复核后以上 findings 均关闭，当前 open findings = 0。

## 非阻塞观察（不计入 blocking findings）

- **N-01 证据版本钉定/任务卡回填**：任务卡 AC-04 仍引用 `9836b81b`（前置 `b04810f1`），两份摘要 `code_commit=01e8890`（base），不是实现提交；对应实现提交的运行是 `2a773488`（`870251d`）。`bfb65e1`/`492afd0` 都没有新的 OBS 运行。建议任务卡改引 `2a773488` 并写明 `870251d..492afd0` 的差异（端口守卫 + 客户端失败/复用修复）；另卡内仍写“PR 待建”，而 PR #78 已 OPEN、run `48373915265` 全绿，作者签收前应回填。`870251d` 摘要曾硬编码 `user_obs_untouched=true`，`bfb65e1` 已删除该字段，这个收紧是正确的。
- **N-02 “全部源”的口径**：`GetInputList` 只返回 inputs，不含 scenes/groups；若 AC-01 的“全部源”要求覆盖场景源，当前实现仍不完整。本审查未把它计为失败，因为任务卡设计沿用了 `list_inputs`、用户案例的 6 个源是输入源；建议负责人在任务卡确认该口径。
- **N-03 创建后刷新会丢选中源**：首次推送创建 LUT 后，持久化的 `obs/filter` 仍是空串；下一次刷新时源已经有 `YX 调色 LUT`，`_restore_obs_target` 的精确 `(source, filter)` 匹配失败，选中项回到第一个源。实测选中 `B` 后刷新会变成 `A`。对多源工作流可能静默换目标；建议保存的 filter 为空时按 source 回退匹配，或在 `created=true` 后更新当前项数据。AC-03 的“空 filter 持久化”本身已通过。
- **N-04 隔离工具的还原窗口**：`write_websocket_config(global_ini, port)` 在 `tools/run_obs_source_list_case.py:241` 修改配置，但 `try/finally` 的还原从 `:265` 才开始；若随后 `sha256(OBS)`/`OBS --version` 等摘要构造步骤失败，便携宿主的 `global.ini` 不会被还原（只影响 `review/runtime-private` 私有宿主，不触及用户 OBS）。建议把配置写入移入 `try` 或先构造摘要再改配置。另 `obs.terminate()` 在 Windows 是强制终止而非优雅退出，AC-04 的“OBS 退出”只能理解为进程终止。
- **N-05 剩余测试边界**：F-01/F-02 已由新用例覆盖；仍缺：多重同名冲突（审查者手工验证到 `YX 调色 LUT 3`）、未指定 `source_name` 时断言“没有发送 `CreateSourceFilter`”、UI 空 `filter` 持久化、源上多个 `clut_filter` 的 UI 折叠行为、op=9（RequestBatchResponse）跳过。建议后续补，不阻塞本轮。
- **N-06 `enabled` 哨兵**：无 LUT 源的 `enabled=False` 只是“没有滤镜可启用”的哨兵，不是“源被禁用”；当前 UI 不消费该字段，但旧消费方若把 `sources[].enabled` 当源启用状态会误读。建议在字段注释/任务卡写明语义，或对无滤镜源用 `None`。
- **N-07 `create_filter=False` 的复用边界**：F-02 的回退在 `create_filter=False` 时同样生效；若指定 `filter_name` 缺失但源上已有其它 LUT，新代码会复用并写 OBS，而 `bfb65e1` 的旧代码在同样输入下抛“没有找到 LUT 滤镜”。UI 不传 `create_filter=False`，且复用目标仍是源上的 LUT 滤镜、不新建；若任务卡“create_filter=False 恢复旧行为”要求逐字保留，应把回退限定在 `create_filter=True` 并补用例。本审查按非阻塞处理。

## 修复复核与版本

- 复核版本：`492afd08d58cc7359d092322c4ddeee0d2d78291`；增量范围 `bfb65e1..492afd0` 仅 `product/yx_cwb_ui/obs_push.py` 与 `product/tests/test_ui_obs_push.py`（+85/−16）。审查者未修改被审文件、未提交；F-01/F-02 均关闭，`open_findings=0`。
- 精确版本检查：定向 `test_ui_obs_push` 22 OK；两模块 67 OK；全量产品 627 OK（2 skip）；portable 通过；pull_request CI run `48373915265` 六个 job 全绿；`git diff --check` exit 0；工作树除本审查的两个未跟踪文件外干净。
- 随附 `docs/engineering/evidence/P7-UI-S9-OBS-SOURCE-LIST-01-review.json`（decision=pass、open_findings=0、AC-01..AC-04 pass）。

## 未检查/未测及原因

- 未由审查者启动 OBS，未对真实 OBS 复现“源被删除/拒绝创建”的失败响应；F-01/F-02 的证据是 obs-websocket v5 协议 + 审查者脚本化 socket。真实 OBS 的失败路径、`ResourceNotFound` 具体 code/comment 未实测。
- AC-04 依赖作者在 `review/runtime-private` 的隔离 OBS 30 运行（`2a773488`，实现提交 `870251d`）；审查者只核对摘要字段与哈希/还原标志，未重跑 tip `492afd0` 的 OBS 实机，不把该项作为独立 QA 通过。
- 未在客户播出 OBS、真实相机/采集卡/4K60/HDR、安装包/签名/客户安装环境验证；任务卡本身也标注这些为 not_run。
- 未做 UI 视觉走查（仅在 offscreen 下跑 Qt 单测和持久化脚本）；GitHub hosted CI 绿只说明 CI 定义内的检查通过，不替代 OBS/设备/安装验收。
- 全量产品测试本机 627 项通过（2 项 skip），未做覆盖率统计。

## 结论

**reviewed（pass）**：`492afd0` 上 AC-01..AC-04 通过（AC-04 为作者隔离实测、审查者未重跑），F-01、F-02 已关闭，open findings = 0；N-01..N-07 为非阻塞观察。本结论不代替 QA、合并、发布或安装授权。
