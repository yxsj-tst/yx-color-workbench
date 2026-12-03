# P7-S4 QA

- 版本commit/产物hash、环境：`fad04d82a6811d849f73d268de34da1ef62773bc`；基线 `origin/main`=`1c3f912e69544b6d01941e0b804f189aa403eb06`；PR #8 head/base 与上述 SHA 一致；Windows 10；Python 3.12.10。产品树相对已审查 tip `85973719cb0e722e16b435b665742ecb33a4e36a` 无差异，`fad04d8` 只追加审查文档。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `5ef53670`。未修改产品代码或测试，未启动 OBS/GPU/UI，未推送，未合并。审查证据 `P7-S4-review.json` 与产品 tip 一致，`decision=pass`、`open_findings=0`，本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 给定合法 128 字节 CWBP 头，编解码字段往返一致；magic/version/size/format/stage/token 非法则拒绝 | `test_round_trip_and_size`、`test_rejects_illegal_fields_on_pack`、`test_unpack_and_consumer_reject_corrupt_bytes` 通过。仓库外探针：22 个字段偏移与 docs/113 布局一致；手工 128 字节（不经 `pack_header`）的坏 magic、`header_size=64`、`version=2`、`format_code=99`、`stage=3`、`session_token=0` 均使 `unpack_header` 抛 `ProtocolError`，已绑定消费者的 `availability` 为 `unavailable/invalid_header`。64 字节与 129 字节同样拒绝。线上前 4 字节等于 `struct.pack("<I", 0x43574250)` | pass |
| AC-02 | 心跳过期或 producer 非 alive 时，可用性为 `unavailable` 加稳定 reason | `test_heartbeat_and_producer_gates` 与 `test_default_heartbeat_timeout_is_2000ms` 通过。探针：默认超时 2000 ms；`now=2000` 仍为 `live`，`now=2001` 为 `heartbeat_timeout`。`producer_alive=0` 且心跳也已过期时 reason 为 `producer_gone` | pass |
| AC-03 | 重连沿用旧 token 则拒绝；换新 token 可建立新会话 | `test_reconnect_requires_new_token` 与 `test_new_token_never_zero_and_avoids_forbidden` 通过。探针：token 111 重连抛 `ProtocolError`；换 222 后 `active_token=222`；旧 111 的 `availability` 为 `unavailable/token_mismatch`；token 0 在 `validate_header` 被拒绝 | pass |
| AC-04 | `short_edge` 为 0 时保留，越界钳制到 `[720, 2160]`；宽或高为 0 时视为无帧 | `test_short_edge_normalize_and_header_zero_preserved` 与 `test_no_frame_when_geometry_or_handle_missing` 通过。探针：0 保持 0，719→720，2160 保持，2161→2160；`make_live_header(short_edge=0)` 经 pack/unpack 后仍为 0。`1280×0`、`0×720`、`0×0` 的 reason 都是 `no_frame` | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`fad04d82a6811d849f73d268de34da1ef62773bc`。
  - `git rev-parse origin/main`：`1c3f912e69544b6d01941e0b804f189aa403eb06`。
  - `git diff --name-only origin/main...HEAD`：12 个文件；无 `contracts/` 路径，无 OBS 宿主、GPU 或 UI 运行时接线文件。`yx_cwb_s4` 仅依赖 `__future__`、`struct`、`dataclasses`、`secrets` 与包内模块。
  - `python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v`：Ran 10，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 80，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；CI 单测 29 OK，portable 向量与契约检查通过。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0，无输出）。
  - 可选 `python -B tools/ci/merge_preflight.py --pr 8`：exit 2，`status=blocked`，blocker 仅为 `review_attestation_missing`、`qa_attestation_missing`、`authorization_attestation_missing`；`merge_executed=false`；head/base 与本地一致；`CI_run_id=47221978684`。这是缺签收时的预期阻断，不是产品失败。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖合法头往返与 docs/113 偏移、解码侧与消费者入口对坏头的拒绝、默认心跳边界、producer 退出优先于超时、旧 token 重连拒绝与新 token 建会话、`short_edge` 0 保留与钳制、单边几何无帧，以及 S1+S2+S3+S4 产品回归和 portable CI。此切片无持久化、无外部数据 I/O；未发现隐私影响。`8597371..HEAD` 的 `product/` 差异为空。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口。未做真实共享纹理、句柄生命周期、docs/90 全套判定顺序（capture_id、binding_generation、旧帧预算、`writes_issued`）、并发压力或 windows suite；这些不在本纯逻辑验收命令内。docs/113 常数表整数 `0x43574250` 的小端字节不是 ASCII `CWBP`（探针确认 `blob[:4] != b"CWBP"`）。两侧共用这一个整数，独立审查将此记为非阻断残留 R-01。`frame_seq` 倒序、`close()` 与 `heartbeat_in_future` 仍无单独用例。这些残留不构成 AC 失败，也不记入 open findings。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务纯逻辑切片质量，不代表 OBS/GPU/窗口/真机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
