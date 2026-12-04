# P7-A2 QA

- 版本commit/产物hash、环境：QA 前 tip `c5db70b210d09d55c45f1c812af2418402b95e4b`；基线 `origin/main`=`b55b6ada3d67a74cacd3160b0737411418c404f0`；PR #15 head/base 与上述一致（head `codex/p7-a2-isolation-run-pack`，OPEN）。产品 tip（已审查）`949b11ae5a6642fa57e719f57b9f688f92f759e5`；`c5db70b` 是审查文档提交；`git diff --exit-code 949b11a HEAD -- product/` 为 0，产品树无差异。Windows 10.0.26300；Python 3.12.10。抽查 SHA-256 与独立复核记录一致：`__init__.py` `375217B4E1A5D22080C7518B4629E013531592915E3FC110892D1FDBFED8C5ED`，`procedures.py` `3887B2B4C5B497A26DA354EBE9C117944373E02390143573240BB3F67F30E552`，`protocol.py` `D1ECE74E68B245E10A5E5C5E9C1F1D810A6A869F034BB5BCDC64DB21C13B512C`，`runbook.py` `9AEC29BD461F22FAC283A7BA54B958122726C6A21636A20BD587B3BFC3195736`，`test_a2_runbook.py` `594B8701D0660639BD0511C009AD0747B411F74116604A80A2AF287877448A1E`。
- 执行者/独立性：独立 QA；上下文 `cursor-qa.p7-a2-isolation-run-pack.q15`；不是作者 `cursor-author.p7-a2-isolation-run-pack`，也不是独立 reviewer `cursor-review.p7-a2-isolation-run-pack.r15`。未修改产品代码或测试，未启动 OBS/GPU/UI，未合并，未发 GitHub attestations，未以签收跑 merge-preflight 资格。审查证据 `P7-A2-review.json` 仍为 `decision=pass`、`open_findings=0`，本记录不改该文件。行为探针只读导入 `product/yx_cwb_a2`（及 A1 导出路径）。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 五条 procedure 与 A1 `FUNCTIONAL_IDS` 完全对齐，且均 `requires_obs=true`；title 与 A1 目录一致 | 探针：`PROCEDURE_IDS == FUNCTIONAL_IDS`（F01–F05）；五条 `requires_obs is True`；每条 `title` 等于 A1 `FUNCTIONAL_ITEMS`。`test_procedures_align_with_a1_functional_ids` 通过。独立审查已关闭 M3/M6/M10 | pass |
| AC-02 | 无授权不能记 pass；缺必填证据字段不能 pass；空 list 证据拒绝 | 探针：未授权 `record(..., pass)` → `ProtocolError: procedure pass requires isolation_authorized`。授权下 F01 缺 `binding_id` → `missing evidence field binding_id`；F04 `negative_codes=[]` → `negative_codes empty`。`test_unauthorized_pass_rejected` 与 `test_pass_requires_evidence_fields` 通过。审查 B-01/R-01 已关 | pass |
| AC-03 | `mark_all_not_run` + 工程 all_pass → `engineering_ready`，`isolation_pass=false`；导出前必须 `begin` | 探针：未授权全 `not_run` 导出后 status=`engineering_ready`，`isolation_pass=false`，`customer_install_authorized=false`。未 `begin` 但 `results` 已满五条 → `ProtocolError: begin() required before export`。对应单测与 B-02 关闭记录一致 | pass |
| AC-04 | 授权且五条 pass + 工程 all_pass → `isolation_pass`；`customer_install_authorized` 仍 false | 探针：授权全 pass 导出后 status=`isolation_pass`，`isolation_pass=true`，`customer_install_authorized=false`。`test_authorized_full_pass_can_isolation_pass` 通过。这是内存门禁，不是隔离 OBS 或客户安装通过 | pass |

- 必跑命令：
  - `git fetch` + `gh pr view 15`：pass；headOid=`c5db70b210d09d55c45f1c812af2418402b95e4b`。
  - `git rev-parse HEAD`（QA 前）：`c5db70b210d09d55c45f1c812af2418402b95e4b`。
  - `git rev-parse origin/main`：`b55b6ada3d67a74cacd3160b0737411418c404f0`。
  - `git diff --name-only origin/main...HEAD`：11 个文件；**无 `contracts/`**。`product/` 相对 `949b11a` 无差异。`product/yx_cwb_a2` 无 `subprocess`/`socket`/`Popen`/`taskkill` 命中。
  - `python -B -m unittest discover -s product/tests -p "test_a2_*.py" -v`：Ran 7，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py"`：Ran 122，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 681 文件、frozen pins 7；CI 单测 29 OK。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖 procedure 与 A1 对齐、未授权 pass、具名缺证与空 list、未 begin 导出门禁、未授权全 not_run 导出、授权全 pass 导出且客户安装旗标恒 false，以及全产品 122 与 portable CI。探针未写仓库、未启动 OBS。README/任务卡仍写无 OBS 时不得宣称隔离验收通过，客户安装另授权。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装。未在本地跑 `--suite windows`。未重跑独立审查的完整变异矩阵；本记录只在未改产品的树上做行为探针并确认审查关闭项仍由现有测试覆盖。`P7-A2-verification.txt` 仍是作者自述；本 QA 自行看到 A2 7 OK、全产品 122 OK。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务的隔离步骤书/记录门禁切片质量。内存里凑齐授权和全 pass 会把裁决标成 `isolation_pass`，同时 `customer_install_authorized` 仍为 false。这不代表隔离 OBS、G2 或客户安装通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
