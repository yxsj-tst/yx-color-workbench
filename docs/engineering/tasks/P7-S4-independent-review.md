# P7-S4 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-s4-preview-session`，tip `62b9f3ef66f97eda74a686f030f36fd59ef38517`（`git rev-parse HEAD`）。相对 `origin/main...HEAD` 2 个提交：`9de2022` feat（产品与任务卡）、`62b9f3e` docs（只给 `P7-S4.md` 加上 PR #8 链接）。`9de2022..HEAD` 的 diff 只有这一行文档。
  - 变更文件（10）：`product/yx_cwb_s4/{__init__,header,protocol,session}.py`、`product/tests/test_s4_session.py`、`docs/engineering/tasks/P7-S4.md`、`P7-S4-review-package.md`、`P7-S4-verification.txt`、README 状态行、`P7-S3.md` 合并状态行。`git diff --name-only origin/main...HEAD` **无 `contracts/`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-S4.md`（AC-01..AC-04）、`P7-S4-review-package.md`、ADR 0007、docs/113、docs/90（F04 语义）、docs/119 §1 S4。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/8
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者非作者；只读源码与测试。变异在仓库外临时副本（`%TEMP%\s4mut`，每项从仓库 `product/` 重新复制）执行。未改仓库产品代码；未启动 OBS/GPU/UI；未 push、未合并、未写 evidence JSON、未 commit。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - 128 字节布局是否按 docs/113 的偏移落地（独立探针，不是只看自环往返）；
  - 越界扫描：`product/yx_cwb_s4` 仅使用 `struct` / `dataclasses` / `secrets` 与包内模块（无 UI toolkit、socket、OBS、GPU、文件 I/O）；diff 无 `contracts/`。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v` → **Ran 7 tests / OK**。与作者 `P7-S4-verification.txt` 的 7 OK 一致；该文件仍是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 合法 128 字节往返；magic/version/size/format/stage/token 非法则拒绝 | 符合当前实现。共享 `validate_header` 拒绝 magic/version/`header_size`/format/stage/token=0；`unpack_header` 拒绝非 128 字节。独立探针：22 个字段的偏移与 docs/113 布局一致 | **部分**。往返与 pack 路径上的 magic/version/format/stage/token=0、以及 64/129 字节长度被钉住（M1/M2/M15/M16/M17/M18 被杀死）。删掉 `header_size` 字段检查（M6）、`unpack_header` 不再调用 `validate_header`（M12）、`availability` 把非法头改判 live（M25）**全部存活** | 编码侧拒绝已钉；解码与消费者入口未钉（见 B-01） |
| AC-02 心跳过期或 producer 非 alive → `unavailable` + 稳定 reason | 符合。`age > timeout` 为 `heartbeat_timeout`；`producer_alive=0` 为 `producer_gone`。探针：age 恰好等于 2000 ms 仍为 `ok`（与「超过」一致），等于 2001 ms 为 `heartbeat_timeout`；两者同时成立时 reason 为 `producer_gone` | **钉住门禁本身**。去掉超时判断（M3）与去掉 producer 判断（M9）均被杀死。默认超时改成 `10**12`（M20）、`>` 改成 `>=`（M23）、去掉未来心跳判断（M10）存活 | AC-02 已钉；默认值与边界见残留 |
| AC-03 旧 token 重连拒绝；新 token 可建立会话 | 符合。`_bind_token` 拒绝当前 token 与已退休 token；`open_session` 与 `reconnect` 共用这一处。新 token 路径把 active 换成 222，旧 111 的 `availability` 为 `token_mismatch` | **钉住**。只比较 active、不再看退休集合（M4）被 `test_reconnect_requires_new_token` 杀死。token=0 在 `validate_header` 被 M2 杀死。仅删掉 `_bind_token` 里的第二道 `token != 0`（M19）存活，因为 `_coerce` 仍会先校验 | 已钉住 |
| AC-04 `short_edge` 0 保留、越界钳制；宽或高为 0 视为无帧 | 符合当前实现。探针：`normalize` 与 `make_live_header` 对 0 保持 0；719→720、2160 保持、2161→2160。`1280×0` 与 `0×720` 的 availability reason 都是 `no_frame`。`gpu_handle_key=0` 也是 `no_frame` | **部分**。钳制函数被 M5 杀死；`gpu_handle_key=0` 被 M11 杀死。只看宽或只看高（M7/M8）存活；在 `validate_header` 里拒绝 `short_edge==0`（M24）存活。现有几何用例是宽高**同时**为 0 | 钳制已钉；「宽或高」和头路径上的 0 未钉（见 B-02） |

### 变异检查汇总（临时副本，25 个）

规定项 M1–M5 全部被杀死。下表其余项是对照 AC 与 docs/113 追加的。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** 坏 magic 放行；**M2** `validate_header` 放行 token=0；**M3** 心跳超时不判断；**M4** 退休 token 可重绑；**M5** `short_edge` 不钳制；M9 忽略 `producer_gone`；M11 忽略 `gpu_handle_key==0`；M15 去掉 128 字节长度检查（64 字节变成 `struct.error`，用例 ERROR）；M16 不查 version；M17 不查 format；M18 不查 stage |
| **存活** | **M6** 不查 `header_size` 字段；**M7** 几何只看宽；**M8** 几何只看高；**M12** `unpack_header` 直接返回、不再 `validate_header`；**M24** `validate_header` 拒绝 `short_edge==0`；**M25** 非法头在 `availability` 里改判 `live/ok` |
| 存活（残留，非本次 blocker） | M10 未来心跳当 live；M13 未知 flags 放行；M14 reserved 非 0 放行；M19 只删 `_bind_token` 的 token=0；M20 默认超时改成 `10**12`；M21 `close()` 空操作；M22 从允许集合去掉 format 2；M23 超时比较改成 `>=` |

### Blocker（须修测试后再复核；下列路径上的产品逻辑与 AC 一致，问题是假绿）

- **B-01（AC-01 解码与消费者拒绝没被钉住）**
  - 文件：`product/yx_cwb_s4/header.py:79`（`header_size`）、`header.py:156`（`unpack_header` 末尾的 `validate_header`）、`product/yx_cwb_s4/session.py:106-109`（`invalid_header`）、`product/tests/test_s4_session.py:42-57`。
  - 复现：删掉 `header_size` 那条 `require`（M6），或把 `unpack_header` 改成 `return header`（M12），或把 `availability` 的 `except` 改成返回 `{"status":"live","reason":"ok"}`（M25），7 个测试仍全绿。
  - 未变异代码上的对照（手工，非测试）：合法包前 4 字节改成 0 后，`unpack_header` 抛 `ProtocolError: invalid magic`；`header_size` 字段改成 64 抛 `invalid header_size`；已绑定消费者对这段坏 magic 字节返回 `unavailable/invalid_header`。
  - 影响：AC-01 写的是编解码都要拒绝。现在 magic/version/format/stage/token=0 只在 `pack_header` 上被断言。字节长度（64 与多 1 字节）是另一条检查，M15 已被杀死，不能代替 `header_size` 字段。消费者真正吃字节的入口（`availability` / `unpack_header`）可以整段停用校验而仍然全绿。
  - 建议：用 `struct` 手工拼满 128 字节，覆盖坏 magic、`header_size=64`、`version=2`。`unpack_header` 必须抛 `ProtocolError`；同一 blob 交给 `availability` 必须是 `unavailable` + `invalid_header`。不要用 `pack_header` 去生成非法头，它会在打包前拒绝，测不到解码侧。

- **B-02（AC-04「宽或高为 0」和头路径上的 `short_edge=0` 没被钉住）**
  - 文件：`product/yx_cwb_s4/header.py:61-62`、`header.py:94-97`；`product/tests/test_s4_session.py:76-80`、`114-120`。
  - 复现：`has_geometry` 改成 `return self.width > 0`（M7）或 `return self.height > 0`（M8），7 个测试仍全绿。现有无帧用例是宽、高同时为 0，单边为 0 时两条变异都仍然走 `no_frame`。在 `normalize_short_edge` 之后加 `require(normalized != 0)`（M24），7 个测试仍全绿，因为 0 只断言在纯函数上，`make_live_header` / `validate_header` 没有走这条。
  - 未变异代码上的对照：`1280×0` 与 `0×720` 的 reason 都是 `no_frame`；`make_live_header(short_edge=0)` 的字段为 0，pack/unpack 后仍为 0。越界钳制本身是对的，M5 已被杀死。
  - 影响：AC-04 的「宽或高为 0」和「0 保留」在产品入口上是假绿。只改测试即可，不必改门禁实现。
  - 建议：补 `width=0,height=720` 与 `width=1280,height=0` 两条 `no_frame`；`make_live_header(short_edge=0)` 经 pack/unpack 后 `short_edge` 仍为 0。

### 非阻断（Major / Minor）

- **R-01（Major，契约字节须先拍板）线上 magic 是 `PBWC`，不是字符 `CWBP`。** `MAGIC = 0x43574250` 按 little-endian 打包后，前 4 字节为 `50 42 57 43`。若按布局表把 ASCII `CWBP` 放进小端 u32，整数值应是 `0x50425743`。docs/113 常数表写的是 `0x43574250`，布局表又写「必须 = CWBP」；本仓库其它 magic（如 `YXCS3B01`）是按字节原样比较的。本刀生产者和消费者共用这一个整数，所以单测自洽，也不把某一种读法当成实现写错。升机器契约或写原生消费者之前要选定这 4 个字节，并加一条 `blob[:4]` 断言。在选定之前不要写 `blob[:4] == b"CWBP"`，那会和当前整数实现冲突。
- **R-02（Major，建议与 blocker 同批补测）** docs/113 要求未知 flags 与 `reserved*` 非 0 拒绝。实现会拒绝（探针：`flags=2`、`reserved0=1` 均 `ProtocolError`）。M13、M14 存活。
- **R-03（Major，建议同批补测）** 默认心跳超时是 2000 ms，与任务卡一致，但没有任何用例读这个默认值。M20（构造器默认改成 `10**12`）存活，因为唯一的超时用例显式传入 `heartbeat_timeout_ms=2000`。补一条使用默认构造、`tick=0`、`now=2001` 必须为 `heartbeat_timeout` 的断言即可杀死它。`age == 2000` 仍为 `ok` 的边界（M23）同样未钉，当前实现与「超过才超时」一致。
- **R-04（Major）内存对象的整数上界没有收口。** `session_token=-1` 与 `session_token=2**64` 都能通过 `validate_header`、被 `open_session` 绑定，并且 `availability` 返回 `live/ok`。`width=2**32` 同样被判 live。`pack_header` 这时抛的是 `struct.error`，不是 `ProtocolError`。AC 与审查包点名的是 token=0 和复用，这两条已被 M2/M4 杀死；`struct.unpack` 出来的线上值也不会越界。建议对 token 使用 `as_int(minimum=1, maximum=2**64-1)`，对其余 u32/u64 字段补上界，并把打包溢出收成 `ProtocolError`。
- **R-05（Minor）** `frame_seq` 倒序在心跳新鲜时仍是 `live/ok`（探针：先绑定 seq=1，再查询 seq=0）。docs/90 的 capture / binding / revision / 旧帧预算没有进这个消费者。任务卡把本刀的「旧帧」落在心跳超时上，AC-02 已钉住该门禁。全套 F04 顺序留给后续接线刀。另一个消费者实例可以绑定本实例已经退休的 token（退休集合不是进程级的），与「单消费者占位」相符。
- **R-06（Minor）** 往返测试把 `capture_id_*` / `binding_generation` / `revision` / `sync_state` 留在 0，共享同一个 `_STRUCT` 的字段对调不会被现有往返发现。本次用非零值按 docs/113 偏移逐项核对，**当前布局是对的**。建议放进 B-01 的手工字节断言，复审不单独把它当 blocker。
- **R-07（Minor）** format 2（`BGRA8_UNORM`）可以被打包（探针），但从允许集合删掉它（M22）仍然全绿。`close()` 会拒绝后续 `availability`（`consumer closed`），M21 空操作存活；关闭不写 OBS 在本刀没有写入口，符合非目标。`heartbeat_in_future`（M10）是额外的 fail-closed，未进 AC。
- **R-08（Minor）文档卫生。** README 与 `P7-S3.md` 只更新了 S3 已合并、S4 为下一刀的状态，没有宣称 GPU/OBS 已通过。`P7-S4-verification.txt` 与本次 7 OK 一致，但是作者自述。

- 修复复核与版本：**无**（首次独立审查，tip `62b9f3e`）。B-01、B-02 修复后需对新 tip 复审；至少重跑 M6、M7、M8、M12、M24、M25，确认被杀死。M13/M14/M20 建议同批补上，不作为本次关闭条件。
- 未检查/未测及原因：
  - 未启动 OBS、GPU、独立窗口（任务非目标，也按本次约束）；
  - 未跑 `product/tests` 全套件；
  - 未把 docs/90 的完整判定顺序（capture_id、binding_generation、250 ms 旧帧预算、`writes_issued`）当作本刀 AC。ADR 0007 的验收第 1 条要到真实预览接线才成立；
  - 并发未测（本模块没有锁）。
- 结论：**changes_requested**（2 个 Blocker，均为 AC 负例未钉住导致的假绿；M1–M5 规定变异已被杀死，已核对的产品路径与 AC 一致）。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。

## 修复复核

- 对象：`git rev-parse HEAD` = `85973719cb0e722e16b435b665742ecb33a4e36a`（`8597371`，晚于首次审查 tip `62b9f3e`）。分支 `codex/p7-s4-preview-session`。该提交改 `header.py`（token/字段上界、`struct.error` 收成 `ProtocolError`、magic 注释）和 `test_s4_session.py`，并更新任务卡/作者验证日志。`session.py` 未改。审查者非作者；变异在 `%TEMP%\s4mut-recheck`（复制 `product/`）。未改产品代码，未 commit / push / merge，未写 evidence JSON。
- 相对 `origin/main...HEAD` 仍无 `contracts/`。
- 命令：`python -B -m unittest discover -s product/tests -p "test_s4_*.py" -v` → **Ran 10 tests in 0.001s / OK**（仓库内与临时副本基线一致）。作者日志也是 10 OK，该日志不是本复核证据。
- 新测试钉的是上次假绿点，不是空断言：
  1. `test_unpack_and_consumer_reject_corrupt_bytes` 用手工 128 字节（不经过 `pack_header`）覆盖坏 magic、`header_size=64`、`version=2`：`unpack_header` 抛 `ProtocolError`，已绑定消费者的 `availability` 为 `unavailable/invalid_header`。
  2. `test_no_frame_when_geometry_or_handle_missing` 分别断言 `1280×0` 与 `0×720` 为 `no_frame`。
  3. `test_short_edge_normalize_and_header_zero_preserved` 与往返用例要求 `make_live_header(short_edge=0)` 经 pack/unpack 后仍为 0。
  4. 同批：`flags=2` 与 `reserved0=1` 在 pack 上拒绝；默认构造器在 `now=2000` 仍 live、`now=2001` 为 `heartbeat_timeout`；`session_token=-1`、`2**64`、`width=2**32` 在 `validate_header` 上拒绝；format 2 可往返。

### 变异（临时副本，改完即还原）

| 状态 | 变异 | 测试结果 |
|---|---|---|
| 被杀死 | **M6** 不查 `header_size` 字段 | `test_unpack_and_consumer_reject_corrupt_bytes` |
| 被杀死 | **M7** 几何只看宽；**M8** 几何只看高 | `test_no_frame_when_geometry_or_handle_missing` |
| 被杀死 | **M12** `unpack_header` 不再 `validate_header` | `test_unpack_and_consumer_reject_corrupt_bytes` |
| 被杀死 | **M24** `validate_header` 拒绝 `short_edge==0` | 往返与 `test_short_edge_normalize_and_header_zero_preserved` |
| 被杀死 | **M25** 非法头在 `availability` 改判 live | `test_unpack_and_consumer_reject_corrupt_bytes` |
| 被杀死 | **M13** 未知 flags 放行；**M14** 三段 reserved 全删 | `test_rejects_illegal_fields_on_pack` |
| 被杀死 | **M20** 默认超时改成 `10**12` | `test_default_heartbeat_timeout_is_2000ms` |
| 被杀死（顺带） | **M23** `>` 改成 `>=`；**M2b** 去掉 token 的 `as_int`；**M22** 去掉 format 2 | 默认超时/边界、token=0 与上界、format 2 往返 |
| 存活（残留，非 blocker） | **M14b** 只删 `reserved1`/`reserved2`；**Mheight** 只去掉 height 的 u32 上界 | 10 OK |

- **B-01 关闭。** M6、M12、M25 被杀死。解码和消费者入口都会拒绝坏 magic / 假 `header_size` / 错 version。
- **B-02 关闭。** M7、M8、M24 被杀死。单边为 0 的几何是 `no_frame`；头路径保留 `short_edge=0`。钳制逻辑未改。
- **R-02 关闭。** M13、M14 被杀死。只删 `reserved1`/`reserved2`（M14b）仍存活：用例只喂了 `reserved0=1`。实现仍拒绝后两段，不单独再开 blocker。
- **R-03 关闭。** M20 被杀死。恰好等于 2000 ms 仍 live 的边界也已被钉住（M23 被杀死）。
- **R-04 关闭（点名的三个值）。** 负 token、`2**64`、`width=2**32` 现在由 `validate_header` 拒绝，M2b 被杀死。只去掉 height 上界（Mheight）仍存活，其余 u32/u64 上界同样只是并列抽样。`struct.error` → `ProtocolError` 的包装没有单独用例，因为这些上界在打包前就已经拒绝。不重开 R-04。
- **R-01 仍在，不阻断。** 注释写明常数表整数的小端字节不是 ASCII 字形顺序；新断言是 `blob[:4] == struct.pack("<I", MAGIC)`，钉住的是这个整数，不是 `b"CWBP"`。docs/113 布局表仍写「必须 = CWBP」。本模块两侧一致，留给机器契约选定线上 4 字节。
- **R-05、R-06、R-07 的未建模部分仍在。** `frame_seq` 倒序与 docs/90 全顺序仍不在本刀。非零 `capture_id` / binding / revision / sync 有往返断言，但 pack/unpack 仍共用布局，字段对调不会被发现。format 2 已由 M22 钉住。`close()` 与 `heartbeat_in_future` 仍无用例。
- 无新增 blocker。
- 结论：**reviewed**（B-01、B-02 关闭；R-02、R-03、R-04 的点名项关闭）。本段是对 `8597371` 的独立修复复核，**不代替 QA，也不构成合并或发布授权**。
