# P7-UI-S6 review

状态：reviewed（修复复核 tip `948b36b`；B-01 关闭；open_findings=0）

- 对象：PR #33 https://github.com/yxsj-tst/yx-color-workbench/pull/33，作者 tip `10c260eb10138df5d338d8d068c6143c7e9fff2b`（`10c260e`）。相对 `origin/main`（`22cebb3`）两个提交：`ffb0825` 实现，`10c260e` 补 PR 链接。任务卡「分支」行仍写 tip `ffb0825`，本次审查记录改为 `10c260e`。diff 25 个文件，无 `contracts/`。
- 独立性：`implementation_context`=`cursor-author.p7-ui-s6-obs-texture-producer`；审查 `cursor-review.p7-ui-s6-obs-texture-producer.r33`；**independent**。审查者非作者。未改产品代码，未改两份作者摘要 JSON，未启动客户机，未把 OBS `not_run` 写成产端 pass。
- 检查范围：AC-01..04、S4P encode/decode、S4T `SOURCE_CROSSPROC`、C 区 claims、crossproc producer/consumer、OBS 模块与隔离 runner、作者摘要与 README。

## AC

| AC | 结论 | 依据 |
|---|---|---|
| AC-01 S4P 协议单测绿；无 GPU | pass | `python -B -m unittest product.tests.test_s4p_publish -v` → 3 OK。`encode_publish` / `decode_publish` 走 `validate_header`，零句柄拒绝。不启动 GPU。 |
| AC-02 本机 crossproc exit 0 + marker_ok + 摘要 | **fail** | 像素通路复现成功，但发布出去的 CWBP 头被产品解码器拒绝。见 B-01。 |
| AC-03 C 区绑定 crossproc 像素；obs_producer / wired 保持 false | pass | `test_crossproc_consume_binds_pixels` OK：像素 `09 08 07 ff`，64×36；`shared_texture_crossproc=true`，`shared_texture_obs_producer=false`，`shared_texture_wired=false`。`bridge.py` 把 `shared_texture_wired` 与 `isolation_pass` 写死为 false。crossproc 不调用 `mark_obs_producer`。 |
| AC-04 OBS 模块可编译；runner 诚实 not_run；无 contracts | pass | 源码在临时目录重编译成功（见下）。作者摘要 `status=not_run`、`module_ready=false`、`obs_producer=false`、`shared_texture_wired=false`。runner 成功分支也把 `shared_texture_wired` 保持 false，且不写 `isolation_pass`。`git diff --name-only origin/main...HEAD` 无 `contracts/`。 |

## 复跑

- `python -B -m unittest product.tests.test_s4p_publish product.tests.test_ui_texture product.tests.test_ui_preview product.tests.test_ui_window product.tests.test_ui_bridge -v` → **30 OK**（含 crossproc 与 local DXGI，未 skip）。
- `python -B -m unittest discover -s product/tests -q` → **Ran 175 tests / OK**（1.095s）。与作者 `P7-UI-S6-verification.txt` 的 175 OK 一致；该文件是作者日志。
- 作者二进制 SHA-256 与摘要一致，未替换：producer `7a86273f…ce4e`，consumer `4cb76781…9c6b`，DLL `77d6b4e7…0e04`。
- 本机再跑 producer（64×36，8s）+ consumer，输出目录在 `%TEMP%\yx-s6-review-crossproc`，**未改** `P7-UI-S6-crossproc-dxgi-summary.json`。consumer exit 0，`status=pass`，`marker_ok=true`，`nt_handle=true`，`obs_producer=false`，adapter `NVIDIA GeForce RTX 5060 Ti`。同时读 `Local\YXColorWorkbenchPreview-v1`：`flags=3`，`short_edge=36`，64×36，`sync_state=2`。`unpack_header` 与 `decode_publish` 均为 `ProtocolError: unknown flags set`。
- `tools/build_s4p_obs_shared_producer.ps1 -Out %TEMP%\yx-s6-review-obs-build` → DLL 生成，SHA-256 `e557da8f…b9b4`。这是审查重编译，不是作者 DLL；作者 DLL 仍在 `review/runtime-private/`。

## 发现

### B-01（阻断）：NT 句柄写进 CWBP `flags` 保留位，产品解码器拒绝该映射

- 文件：`tools/s4p_crossproc_dxgi_producer.cpp:172-185`（NT 时把 offset 12 写成 `1|2`）；`tools/s4p_obs_shared_producer.cpp:107`（同一写法）；`tools/s4p_crossproc_dxgi_consumer.cpp:73-82`（用 bit1 决定 `DuplicateHandle`）；`product/yx_cwb_s4/header.py:88`；`product/yx_cwb_s4p/publish.py:34-40`；`product/tests/test_s4_session.py:140-141`。
- 设计：`docs/113-preview-session-header-draft-v0.md` §3 offset 12 为 bit0=`producer_alive`，其余保留 0。已合入的 `validate_header` 对 `flags=2` 拒绝。`test_rejects_illegal_fields_on_pack` 钉住 `flags: 2`。源码注释写「docs/113 local extension」，草案并没有放开这一位。
- 复现：上述本机探针。映射 `flags=3`，`decode_publish` / `unpack_header` 抛 `unknown flags set`。同一映射上 consumer exit 0 且 `marker_ok=true`。OBS 模块尚未加载（摘要 `not_run`），但 `publish_header` 在 `shared_nt` 时写出同样的 `flags`。
- 影响：本刀要落地的是 CWBP 映射加 DXGI。Python S4P 与 C++ 产端对同一 128 字节不一致：单测侧拒绝的头，工具侧当作成功发布。只把 bit1 清掉、consumer 仍按 bit1 走 NT 时，当前这条 exit 0 通路会改走 `OpenSharedResource`，NT 句柄跨进程打不开。`short_edge` 现写成 `min(width,height)`，64×36 得到 36；`validate_header` 会把低于 720 的非 0 值改成 720（`header.py:67-75`）。flags 修好之后，64×36 头仍不会按原字段稳定解出。docs/113 里 `short_edge` 0 表示无降采样意图，不是纹理短边。
- 建议：`flags` 只保留 `FLAG_PRODUCER_ALIVE`（值 1）。NT 与旧式共享句柄不要占用保留 flag。consumer 可先 `DuplicateHandle` + `OpenSharedResource1`，失败再对原句柄 `OpenSharedResource`；或把 NT 标记放到 `validate_header` 允许的实现定义字段（`sync_state` 已允许，且不得再写进 `flags` / `reserved*`）。64×36 探针的 `short_edge` 写 0。同一改动覆盖 stand-in producer 与 OBS `publish_header`。验收：NT 路径抓到的 128 字节 `decode_publish` 成功，`flags==1`，`width/height/gpu_handle_key` 保持，`short_edge` 不被改写；consumer 仍 exit 0 且 `marker_ok=true`；claims 仍不把 `shared_texture_wired` / `obs_producer` / `isolation_pass` 标真。

非阻断，不单列 open finding：`UiTexturePath.mark_obs_producer` 无调用方；crossproc 把报告里的 `obs_producer` 写成 false，claims 不跟 crossproc 升真。OBS runner 在 `open_ok` 时可以把摘要 `obs_producer` 设为 true，同时 `shared_texture_wired` 仍为 false。当前入库摘要没有走到那条分支。

- 修复复核与版本：无（首次独立审查，对象 `10c260e`）。B-01 修完后对新 tip 复审；至少重抓一条 NT 映射并 `decode_publish`，再跑 S4P 单测、UI texture、crossproc consumer。
- 未检查 / 未测：
  - 未再启动 portable OBS。作者摘要 `P7-UI-S6-obs-producer-summary.json` 保持 `status=not_run`、`module_ready=false`。未把 `shared_texture_wired`、`obs_producer` live、`isolation_pass` 写成 pass。
  - 未跑 F01–F05，未做客户安装/签名，未改 `contracts/`。
  - crossproc 复跑未回写作者摘要 JSON（`work_dir` 与 `report_sha256` 会随 token 变）。
  - 审查重编译的 DLL 哈希与作者 DLL 不同，属新构建，未覆盖 `review/runtime-private/s4p-obs-shared-producer.dll`。
- 结论：**changes_requested**（open finding 1：B-01）。AC-02 的像素与 marker 在本机成立，CWBP 头不被 `decode_publish` 接受。OBS 隔离仍是 `not_run`，不构成共享纹理产端或 `isolation_pass`。本记录不代替 QA，也不构成合并或发布授权。

## 修复复核

- 对象：修复提交 `948b36b2bc882c23fecd7e761bbfee394b031e18`（`948b36b`，本审查文档提交之前的 HEAD；晚于首次审查 `8219747` / 作者原 tip `10c260e`）。`git diff 8219747..948b36b`：producer、consumer、OBS `publish_header`、`tools/run_s4p_crossproc_dxgi.py`、crossproc 摘要、作者 verification。无 `contracts/`，无 claims 改动。审查者非作者。复跑改写过摘要里的 `report_sha256` 与 `work_dir`，语义字段与 `948b36b` 一致，已还原作者摘要，不把临时目录写进本次提交。
- 修复内容：`flags` 只写 `FLAG_PRODUCER_ALIVE`（1）。`short_edge` 写 0。NT 标记改到 `sync_state` bit8（ready=2，NT 时为 258）。consumer 拒绝保留 flag，并拒绝非 0 `short_edge`；`sync_state` bit8 时先 `DuplicateHandle` + `OpenSharedResource1`，失败再走 legacy，反之亦然。OBS `publish_header` 同一布局。runner 在 consumer 之前 `decode_publish`，退出码要求 `status=pass`、`marker_ok`、`flags==1`、`short_edge==0`。
- 复跑：
  - `python tools/run_s4p_crossproc_dxgi.py` → exit 0。`cwbp_decode_ok=true`，`flags=1`，`short_edge=0`，`width=64`，`height=36`，`gpu_handle_key=1308`，`sync_state=258`，`marker_ok=true`，`consumer_exit=0`，`obs_producer=false`，adapter `NVIDIA GeForce RTX 5060 Ti`。producer 日志 `nt=1`。consumer JSON `nt_handle=true`。磁盘二进制与作者摘要一致：producer `c90b8026…6de3`，consumer `7e4e9967…0f02`。
  - `python -B -m unittest discover -s product/tests -q` → **Ran 175 tests / OK**（1.098s）。
- **B-01 关闭。** 现场映射能过 `decode_publish`。`flags` 不再占用保留位。`short_edge` 保持 0，没有被收成 720。NT 路径仍 exit 0 且 marker 匹配。stand-in 与 OBS 源码都改了。
- 无新 blocker。探针 consumer 把非 0 `short_edge` 一律拒绝；本刀探针约定就是 0。产品 `validate_header` 仍接受 720..2160。不单列 open finding。
- 未再启动 portable OBS。`P7-UI-S6-obs-producer-summary.json` 仍是 `status=not_run`、`module_ready=false`、`obs_producer=false`、`shared_texture_wired=false`。该摘要里的插件哈希仍是修复前的 `77d6b4e7…`；当前磁盘 DLL 与 verification 一致，为 `72ef19d1…9b92`。未把 OBS 产端或 `isolation_pass` 标成 pass。未跑 F01–F05，未做客户安装。
- 结论：**reviewed**（B-01 关闭；open_findings=0）。AC-01..04 均为 pass。本段是对 `948b36b` 的独立修复复核，不代替 QA，也不构成合并或发布授权。
