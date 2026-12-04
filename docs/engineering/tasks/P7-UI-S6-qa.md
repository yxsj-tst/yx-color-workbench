# P7-UI-S6 QA

- 版本：QA 对象 tip `4333b221bc7a3b83c77081774b0af142b00e7a87`（`4333b22`）。审查关闭 `a5c1bb5`；B-01 修复 `948b36b`。`4333b22` 只把 OBS 摘要 DLL 哈希刷新为当前 `72ef19d1…9b92`，相对 `a5c1bb5` 无产品代码差异。PR #33 OPEN。base `origin/main` `22cebb3`。
- 环境：本机 Windows；crossproc adapter `NVIDIA GeForce RTX 5060 Ti`；2026-12-04。未启动 portable OBS。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-ui-s6-obs-texture-producer`；审查 `cursor-review.p7-ui-s6-obs-texture-producer.r33`；本 QA `cursor-qa.p7-ui-s6-obs-texture-producer.q33`；independence=`independent`。不是作者，也不是独立 reviewer。未改产品代码，未 merge，未发签收评论。审查证据 `P7-UI-S6-review.json` 仍为 `decision=pass`、`open_findings=0`，本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | S4P 协议单测绿；无 GPU | `python -B -m unittest discover -s product/tests -q` → `Ran 175 tests in 1.089s` / `OK`（无 skip）。含 `test_s4p_publish`：往返、零句柄拒绝、`SOURCE_CROSSPROC` snapshot。该文件注明 No DXGI/OBS。 | pass |
| AC-02 | 本机 crossproc producer+consumer exit 0，`cwbp_decode_ok`，`flags=1`，`short_edge=0`，`marker_ok` | `python tools/run_s4p_crossproc_dxgi.py` exit 0。`status=pass`，`marker_ok=true`，`consumer_exit=0`，`cwbp_decode_ok=true`，`flags=1`，`short_edge=0`，`width=64`，`height=36`，`gpu_handle_key=1308`，`sync_state=258`，`obs_producer=false`。producer `c90b8026…6de3`、consumer `7e4e9967…0f02`、raw `566edf4d…a653` 与入库摘要一致。runner 改写 `report_sha256`（`e21daea1…`）与 `work_dir`（`…czfejkhe`），已还原作者摘要。 | pass |
| AC-03 | C 区绑定 crossproc 像素；`obs_producer` / `shared_texture_wired` 保持 false | 同上 175 OK 含 `test_crossproc_consume_binds_pixels`（无 skip）：像素 `09 08 07 ff`，64×36；`shared_texture_crossproc=true`，`shared_texture_obs_producer=false`，`shared_texture_wired=false`。`bridge.py` 将 `shared_texture_wired` 与 `isolation_pass` 写死为 false。 | pass |
| AC-04 | OBS 隔离摘要诚实 `not_run`；`obs_producer` / `wired` false；无 `contracts/` | `P7-UI-S6-obs-producer-summary.json`：`status=not_run`，`module_ready=false`，`frame_count=0`，`obs_producer=false`，`shared_texture_wired=false`。`git diff --name-only origin/main...HEAD` 无 `contracts/`。 | pass |

- 正常/异常/回归、兼容、恢复/隐私检查范围：crossproc 现场映射可被 `decode_publish` 接受，且 `flags` 保持 1、`short_edge` 保持 0。claims 不随 crossproc 把 `shared_texture_obs_producer`、`shared_texture_wired` 或 `isolation_pass` 升真。OBS 摘要保持 `not_run`。本切片无客户数据持久化。
- 未测及原因/缺陷关联：未启动 portable OBS，未重编译 OBS DLL，未跑 F01–F05，未做客户安装或签名。OBS `not_run` 不是产端 pass，也不是 `isolation_pass`。`shared_texture_wired` 仍为 false。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。不构成 OBS 产端 / `shared_texture_wired` / `isolation_pass`。不构成合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。
