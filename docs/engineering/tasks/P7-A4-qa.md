# P7-A4 QA

- 版本commit/产物hash、环境：QA 前 tip `b9b4363f458d679cd819f2c06eeef8fb2e424e01`；基线 `origin/main`=`f50bd5954770ef89f80968ab5511d90b9fefebd0`；PR #19 head/base 与上述一致（head `codex/p7-a4-signing-vendor-gate`，OPEN）。产品 tip（已审查）`b7f1251829d47adfceb3f35c6171ef9be74533cd`；`b9b4363` 是审查文档提交；`git diff --exit-code b7f1251 HEAD -- product/yx_cwb_a4 product/tests/test_a4_signing_gate.py` 为 0，产品树无差异。Windows 10.0.26300；Python 3.12.10。本 QA 实测 SHA-256：`__init__.py` `1C1FFBEE080388AD45AAD20D073C12ECD7259885A3AE2701DA0F423DF2D56E86`，`candidates.py` `59597D43D10460975C579123AAA37BA2A74F9CA5CD37ED6F8876BE29BCBAB31E`，`gate.py` `CB7B59BF7A95955EE98726F2AEA448559F3DBA0A9FF37B2D84885CB8A233DD26`，`protocol.py` `C66D5309D77DD4070914286FE894A475AF6797C3024F788243B06FD567423537`，`test_a4_signing_gate.py` `8125F717D5345E85087340141C8BCB7FF586DFFA2A07D053D5C0AA045C896C4D`（与独立审查 tip `b7f1251` 一致）。
- 执行者/独立性：独立 QA；上下文 `cursor-qa.p7-a4-signing-vendor-gate.q19`；不是作者 `cursor-author.p7-a4-signing-vendor-gate`，也不是独立 reviewer `cursor-review.p7-a4-signing-vendor-gate.r19`。未修改产品代码或测试，未启动 OBS/GPU/UI，未采购/装证，未合并，未发 GitHub attestations。审查证据 `P7-A4-review.json` 仍为 `decision=pass`、`open_findings=0`，本记录不改该文件。行为探针只读导入 `product/yx_cwb_a4`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 候选恰好 C01–C03；选型未完成；安装/采购/已签名旗标 false | 探针：`CANDIDATE_IDS={C01,C02,C03}`；`len(CANDIDATES)=3`；`OWNER_SELECTED_VENDOR_ID is None`；`selection_status` 三旗标全 false。`test_candidates_exact_ids_and_pending_selection` / `test_selection_status_refuses_customer_install` 通过。独立审查已杀死 M1/M4/M5 | pass |
| AC-02 | 未选型时 evaluate 对 signed/unsigned 均拒绝交付 | 探针：`artifact_signed=False/True` 均 `customer_delivery_allowed=false`、`reason=owner_selection_missing`、`customer_install_authorized=false`。对应单测通过；审查 M2 已关 | pass |
| AC-03 | 未选型时 assert 对 signed/unsigned 均抛错 | 探针：两侧均抛 `ProtocolError: owner has not selected a signing vendor`。对应单测通过；审查 M3 已关 | pass |
| AC-04 | 无购证/安装/OBS 副作用；无 isolation_pass / 客户安装通过 / 供应商已选定宣称 | 探针：`product/yx_cwb_a4` 无 `isolation_pass`/`subprocess`/`socket`；旗标恒 false；portable 末行 `OBS_runtime_device_delivery=not_run`。任务卡/README 仍写另授权 | pass |

- 必跑命令：
  - `git fetch` + `gh pr view 19`：pass；headOid=`b9b4363f458d679cd819f2c06eeef8fb2e424e01`。
  - `git rev-parse HEAD`（QA 前）：`b9b4363f458d679cd819f2c06eeef8fb2e424e01`。
  - `git rev-parse origin/main`：`f50bd5954770ef89f80968ab5511d90b9fefebd0`。
  - `git diff --name-only origin/main...HEAD`：12 个文件；**无 `contracts/`**；不改 `product/yx_cwb_a[123]`。产品相对 `b7f1251` 无差异。
  - `python -B -m unittest discover -s product/tests -p "test_a4_*.py" -v`：Ran 4，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py"`：Ran 134，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 714 文件、frozen pins 7；CI 单测 29 OK。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖候选目录精确性、未选型状态旗标、evaluate/assert 对 signed/unsigned 的 fail-closed 行为，以及全产品 134 与 portable CI。探针未写仓库、未启动 OBS、未采购。README/任务卡仍写无隔离 OBS 不得记 pass、客户安装另授权、G1。
- 未测及原因/缺陷关联：按约束未采购证书、未安装、未代签、未启动 OBS、未做客户机安装。未在本地跑 `--suite windows`。未重跑独立审查的完整变异矩阵；本记录只在未改产品的树上做行为探针并确认审查关闭项仍由现有测试覆盖。`P7-A4-verification.txt` 仍是作者自述；本 QA 自行看到 A4 4 OK、全产品 134 OK。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务的签名供应商候选登记与未签名客户交付门禁切片质量。`OWNER_SELECTED_VENDOR_ID` 恒 None；`customer_delivery_allowed` / 安装/采购/签名旗标恒 false。这不代表供应商已选定、已签名交付、隔离 OBS 或客户安装通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
