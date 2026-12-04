# P7-A3 QA

- 版本commit/产物hash、环境：QA 前 tip `7ac8885241e7d68b1088f6fd7bbff87c5be3a5e4`；基线 `origin/main`=`162ce326d9f9d742e78c2633a758c1527155f8cd`；PR #17 head/base 与上述一致（head `codex/p7-a3-engineering-ready-export`，OPEN）。产品 tip（已审查）`eb5e695b42e78430be58848085876f43ea9e1d7c`；`7ac8885` 是审查文档提交；`git diff --exit-code eb5e695 HEAD -- product/` 为 0，产品树无差异。Windows 10.0.26300；Python 3.12.10。本 QA 实测 SHA-256：`__init__.py` `8F46F2EBC7647F2CF63C60815BB239C05152365440F58C7D62E57A3F8D38EA29`，`__main__.py` `19F0EAD31D31FEA017022630C143BF8E1C71F589F9E3671E6BB83A9307472339`，`export.py` `990905B62F5AA6DC935EEDA3FA434D195E5C069CEE592802E35808B2E73AD085`，`packages.py` `37C35BF4B01F12A99604A888ADF59A68BAFC85262DA5E720E4B054AE9C35F3E7`，`protocol.py` `76378BF3384F320D40410B81AC10AB313F5677AAF93EBEBE08C78BA963119D6C`，`test_a3_export.py` `01FA0F7D7C32F96FCE2D55694272CE1996C6F03641F6D090953DDB182A85BBBC`（与独立复核 tip `eb5e695` 的测试钉一致；产品五文件相对该 tip 无差异）。
- 执行者/独立性：独立 QA；上下文 `cursor-qa.p7-a3-engineering-ready-export.q17`；不是作者 `cursor-author.p7-a3-engineering-ready-export`，也不是独立 reviewer `cursor-review.p7-a3-engineering-ready-export.r17`。未修改产品代码或测试，未启动 OBS/GPU/UI，未合并，未发 GitHub attestations，未以签收跑 merge-preflight 资格。审查证据 `P7-A3-review.json` 仍为 `decision=pass`、`open_findings=0`，本记录不改该文件。行为探针只读导入 `product/yx_cwb_a3`（及 A1/A2 导出路径）；缺包夹具与写入探针写在临时目录。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 健康树 + CI 真值 → 导出 `engineering_ready`，功能项全 `not_run`，两旗标 false | 探针：`status=engineering_ready`；`isolation_authorized/isolation_pass/customer_install_authorized` 均为 false；`acceptance_packages=['yx_cwb_a1','yx_cwb_a2','yx_cwb_a3']`；inventory 覆盖三包前缀；功能项全集与 A1 `FUNCTIONAL_IDS` 对齐且全 `not_run`。`test_healthy_repo_exports_engineering_ready` 通过。独立审查已关闭 M1/M2 | pass |
| AC-02 | CI 假或禁路径命中 → 导出失败 | 探针：`portable_ci_ok=False`、`windows_ci_ok=False`、`tracked_paths` 含 `review/runtime-private/secret.txt` 均抛 `ProtocolError: export requires engineering_ready`。对应单测与审查 M3 关闭记录一致 | pass |
| AC-03 | 缺 a1/a2/a3 包 → 导出失败；清单精确为三包 | 探针：空 `product/` → `missing acceptance package yx_cwb_a1`。`ACCEPTANCE_PACKAGES == ("yx_cwb_a1","yx_cwb_a2","yx_cwb_a3")`。`test_acceptance_packages_exact_tuple` 与缺包用例通过。独立复核已杀死 M5（B-01 关闭） | pass |
| AC-04 | 写入路径拒绝篡改后的 `isolation_pass=true`（及客户安装授权为真） | 探针：篡改 `isolation_pass=True` → `refusing to write isolation_pass`；篡改 `customer_install_authorized=True` → `refusing to write customer install auth`；合法报告 roundtrip 成功且两旗标仍 false（inventory 14）。审查 M4/M6（R-01）已关 | pass |

- 必跑命令：
  - `git fetch` + `gh pr view 17`：pass；headOid=`7ac8885241e7d68b1088f6fd7bbff87c5be3a5e4`。
  - `git rev-parse HEAD`（QA 前）：`7ac8885241e7d68b1088f6fd7bbff87c5be3a5e4`。
  - `git rev-parse origin/main`：`162ce326d9f9d742e78c2633a758c1527155f8cd`。
  - `git diff --name-only origin/main...HEAD`：12 个文件；**无 `contracts/`**。`product/` 相对 `eb5e695` 无差异。`product/yx_cwb_a3` 仅 `__main__.py` 用 `subprocess` 跑 `git ls-files`（CLI 清单）；无 `socket`/`Popen`/`taskkill`。
  - `python -B -m unittest discover -s product/tests -p "test_a3_*.py" -v`：Ran 8，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py"`：Ran 130，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；仓库卫生 698 文件、frozen pins 7；CI 单测 29 OK。输出末行 `OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（exit 0）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖健康导出与三旗标 false、portable/windows CI 假、禁路径、缺验收包、精确 a1/a2/a3 元组、写入拒绝 isolation_pass 与 customer_install、合法 roundtrip，以及全产品 130 与 portable CI。探针未写仓库、未启动 OBS。README/任务卡仍写无隔离 OBS 不得记 pass、客户安装另授权、G1。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装。未在本地跑 `--suite windows`。未重跑独立审查的完整变异矩阵；本记录只在未改产品的树上做行为探针并确认审查关闭项仍由现有测试覆盖。`P7-A3-verification.txt` 仍是作者自述；本 QA 自行看到 A3 8 OK、全产品 130 OK。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务的 engineering_ready 导出/清单/写入门禁切片质量。导出路径恒 `isolation_pass=false` 且 `customer_install_authorized=false`。这不代表隔离 OBS、G2 或客户安装通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
