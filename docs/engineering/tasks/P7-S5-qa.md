# P7-S5 QA

- 版本commit/产物hash、环境：`2e42ffd1474c835aba487d883eaf8a5352a4ec86`；基线 `origin/main`=`a38e535356458e65f5767c334445df90ce00210c`；PR #9 head/base 与上述 SHA 一致；Windows 10.0.26300；Python 3.12.10。产品树相对已审查 tip `fc47e8e39d534905b62a39af133daeffd20c934b` 无差异，`2e42ffd` 只追加审查文档。抽查 SHA-256：`manifest.py` `31795d0af242558f7f04ed1810986d07d44e3dd2a947b9237edbeddb21b7dd3c`，`package.py` `0a75ee87a098c81a9e20c2a2808b5cf8f97825dedb81d4f6ef727b95c21cb3ca`，`restore.py` `e8001f1dbe6e3157ebacb80d529ba2ccd6677c22aa7f578d300f955e31f365a7`，`verify.py` `83c5e54689df8b4c99e202075b61f84d18f0c35c32a402e7b4460abe12c492a6`，`test_s5_backup.py` `9bb30cb21e94b6c85b205324fdea162aaf4179929765a643eadf0b83a53629cf`。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `e76b6e94`。未修改产品代码或测试，未启动 OBS/GPU/UI，未推送，未合并。审查证据 `P7-S5-review.json` 与产品 tip 一致，`decision=pass`、`open_findings=0`，本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 给定合法绑定与 grade/资源，构建得到 `.yxcb` 字节与匹配的外置 sha256；根上有 manifest/grade/resources/integrity | `test_build_layout_and_sidecar`、`test_external_hash_mismatch` 通过。仓库外探针：包长 1737 字节；独立 `hashlib` 与 sidecar `{sha256}  backup.yxcb\n` 一致；根成员为 `manifest.json`、`grade/filter-1.json`、`resources/index.json`、`resources/<sha256>`、`integrity/files.sha256`；`format` 为 `yx-color-workbench.delivery-backup.v0`，`format_version` 为 0；成员名无盘符或绝对路径；包内 integrity 与成员字节一致。任务卡「128+」按已审查口径收成 ZIP 布局加外置哈希，没有单独的 128 字节头 | pass |
| AC-02 | 完整包校验通过；缺 required 资源（B01）、篡改 grade（B02）、未来 schema 无迁移（B05）以稳定诊断码拒绝 | `test_b01_missing_required_resource`、`test_b02_tampered_grade`、`test_b05_future_schema_without_migration`、`test_b05_package_migrations_cannot_self_authorize`、`test_required_resource_content_hash` 通过。探针 reason：完整包 `ok`；缺资源 `missing_required_resource`；旧 integrity 下改 grade `integrity_mismatch`；schema 9 无迁移 `future_schema`；包内 `{from:9,to:0}` 仍为 `future_schema`，`begin_restore` 不建恢复点；`APPROVED_MIGRATIONS` 为空。改 LUT 字节并重写 integrity 与外置哈希后为 `resource_hash_mismatch` | pass |
| AC-03 | 推流中或绑定不在本机清单（B03/B04）时阻止/拒绝，不进入写状态 | `test_blocks_create_while_streaming`、`test_b03_streaming_and_recording_block_restore`、`test_b04_identity_tuple_mismatches_rejected`、`test_begin_restore_rejects_bad_sidecar_without_restore_point` 通过。探针：创建时 `streaming` 或 `recording` 抛 `ProtocolError`。恢复时二者均为 `streaming_or_recording`，`restore_point` 为空且 `applying` 为 false。source 仍在时分别换 install、context、filter，以及换 source，四例都是 `device_mismatch` 且无恢复点。只改 `display_name` 与 `hostname_hash` 仍为 `restore_point_taken`。坏 sidecar 为 `external_hash_mismatch`，无恢复点 | pass |
| AC-04 | 恢复开始时先建恢复点；模拟半写入中断（B06）后重开回到恢复点，不留半恢复 | `test_b06_crash_returns_to_restore_point` 通过。探针：`begin_restore` 后恢复点与 current 的 revision 为 1，pending 为 3，`applying` 为 true，尚未 commit。`dirty_current=True` 后 current 为 3；重开 `rolled_back` / `restore_point`，返回值与 `session.current_grades` 都回到 1，`applying` 为 false，pending 与 `committed_grades` 为空。再次重开为 `idle`，revision 仍为 1 | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`2e42ffd1474c835aba487d883eaf8a5352a4ec86`。
  - `git rev-parse origin/main`：`a38e535356458e65f5767c334445df90ce00210c`。
  - `git diff --name-only origin/main...HEAD`：14 个文件；无 `contracts/` 路径，无 OBS 宿主、GPU 或 UI 运行时接线文件。`yx_cwb_s5` 仅依赖 `hashlib`、`io`、`json`、`zipfile`、`dataclasses`、`copy` 与 `yx_cwb_s2.grade_state`。
  - `python -B -m unittest discover -s product/tests -p "test_s5_*.py" -v`：Ran 12，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 92，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 635 文件、frozen pins 7；CI 单测 29 OK，portable 向量与契约检查通过。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0，无输出）。
  - 可选 `python -B tools/ci/merge_preflight.py --pr 9`：exit 2，`status=blocked`，blocker 仅为 `review_attestation_missing`、`qa_attestation_missing`、`authorization_attestation_missing`；`merge_executed=false`；head/base 与本地一致；`CI_run_id=47366269154`。这是缺签收时的预期阻断，不是产品失败。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖 ZIP 根布局与双层哈希、B01/B02/B05、包内 migrations 不能自证、required 资源内容哈希、创建与恢复在推流或录制中的拒绝、身份四元组、坏 sidecar 不建恢复点、半写入后回到恢复点且再次重开不再处于 applying，以及 S1+S2+S3+S4+S5 产品回归和 portable CI。此切片只在内存中建模，探针未写盘；未发现隐私字段被写入包。`fc47e8e..HEAD` 的 `product/` 差异为空。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装。真实 LUT 许可与安装入口留给后续/S6。没有签名；双层哈希是校验和。独立审查留下的非阻断项仍在：`includes_service_notes=true` 仍能通过清单校验；提交后 `abort_restore` 仍可回到 revision 1；`source_missing` 仍不可达；读取侧仍无路径黑名单。这些不在 AC-01..AC-04 的失败条件里，也不记入 open findings。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务纯逻辑切片质量，不代表 OBS/GPU/窗口/客户机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
