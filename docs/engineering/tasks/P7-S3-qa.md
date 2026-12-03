# P7-S3 QA

- 版本commit/产物hash、环境：`9946f9c2931b73798b6b0e54800f60a60bcbecd6`；基线 `origin/main`=`508244c2abe21d02b78ae7335ff81adbcd12b36a`；PR #7 head/base 与上述 SHA 一致；Windows 10；Python 3.12.10。产品树相对已审查 tip `61602f2ffb9283773670086019d4c22406a72423` 无差异，`9946f9c` 只追加审查文档。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `9cd73ce3`。未修改产品代码或测试，未启动 OBS/UI，未推送，未合并。审查证据 `P7-S3-review.json` 与产品 tip 一致，无硬错误，本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 给定九阶段表，枚举时 id/name/kind 稳定，且与 docs/110 顺序一致 | `test_nine_stages_full_golden` 通过。id 为 0–8；kind 为 record/device/record/lights/record/signal/grade/companion/accept；唯一 `grade` 为 id 6「OBS 调色」。与 docs/110 §3 九行同序。显示名是冻结产品标签（例如「接单对接」对应「接单与负责人」），独立审查已接受为非逐字拷贝。仓库外探针打印的九行与 `STAGE_GOLDEN` 一致 | pass |
| AC-02 | 非调色阶段或连接/目标/信号未满足时 `can_write_obs=false` 且 reason 稳定；仅调色阶段全确认时为 true | 官方用例钉住 `disconnected`、`ambiguous_target`、`target_unconfirmed`、`signal_unconfirmed`、`not_grading_stage` 与 `ok`，且 `snapshot()["can_write_obs"]` 等于 `can_write_obs()`。探针对九个非调色阶段在全确认下均为 `not_grading_stage`，仅 stage 6 为 `allowed/ok` | pass |
| AC-03 | 切换阶段更新当前阶段；不隐式改写 `signal_confirmed` 或连接态；右栏 panel kind 跟随阶段 | 断线壳 `select_stage(6)` 后 `connected` 仍为 false，写门禁与预览 reason 仍为 `disconnected`。全确认壳 6→2→6 后 connected/target/signal/ambiguous 不变，离开调色时 reason 为 `not_grading_stage`，回到 6 后仍为 `allowed/ok`。5→6 且信号未确认时 reason 保持 `signal_unconfirmed`。探针核对九个阶段的 `panel.kind` 与阶段 kind 一致 | pass |
| AC-04 | 断线或无帧时预览为 `unavailable` 加稳定 reason；恢复连接并有新帧后可回到 raw/graded | 断线为 `unavailable/disconnected`，无帧为 `unavailable/no_frame`。断线清除帧与 target/signal 确认；重连后为 `no_frame`，补帧后为 `live/graded`。探针再切到 raw，再次断线、重连、补帧后为 `live/raw`。`snapshot()["preview"]` 与 `layout.C_preview` 的 status/mode 一致 | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`9946f9c2931b73798b6b0e54800f60a60bcbecd6`。
  - `git rev-parse origin/main`：`508244c2abe21d02b78ae7335ff81adbcd12b36a`。
  - `git diff --name-only origin/main...HEAD`：13 个文件；无 `contracts/` 路径，无 OBS 宿主或 UI 运行时接线文件。`yx_cwb_s3` 仅依赖 `copy`、`threading`、`dataclasses` 与包内模块。
  - `python -B -m unittest discover -s product/tests -p "test_s3_*.py" -v`：Ran 13，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 70，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；CI 单测 29 OK，portable 向量与契约检查通过。
  - `git diff --check origin/main...HEAD`：pass（exit 0，无输出）。
  - 可选 `python -B tools/ci/merge_preflight.py --pr 7`：exit 2，`status=blocked`，blocker 仅为 `review_attestation_missing`、`qa_attestation_missing`、`authorization_attestation_missing`；`merge_executed=false`；head/base 与本地一致。这是缺签收时的预期阻断，不是产品失败。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖九阶段枚举、写门禁原因矩阵、阶段往返不授写、断线清确认与清帧、重连后 raw/graded 需新帧、snapshot 与公开返回值一致，以及 S1+S2+S3 产品回归和 portable CI。此切片无持久化、无外部数据 I/O；未发现隐私影响。`P7-S3-review.json` 的 `decision=pass`、`open_findings=0` 指向产品 tip `61602f2`，该 tip 到当前 HEAD 的 `product/` 差异为空。
- 未测及原因/缺陷关联：按约束未启动 OBS/UI。未做 S4 预览字节、共享纹理、S1/S2 运行时接线、多节点图、并发压力、P6 备份 UI 或 windows suite；这些不在本纯逻辑验收命令内，多节点图标志保持 `false`。docs/110 §3 末的部分完成、等待外部、未知信号、开播暂缓未建模，AC 未要求。调色阶段在信号未确认时 `shows_grade_controls=true`，同时 `can_write_obs` reason 为 `signal_unconfirmed`。断线后 `ambiguous_target` 仍为 true，重连后写门禁 reason 仍为 `ambiguous_target`。`get_stage(True)` 在当前实现上抛出 `ProtocolError`。这些残留不构成 AC 失败，也不记入 open findings。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务纯逻辑切片质量，不代表 OBS/UI/真机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
