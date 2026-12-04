# P7-A4 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-a4-signing-vendor-gate`，tip `b7f1251829d47adfceb3f35c6171ef9be74533cd`（`git rev-parse HEAD`，短号 `b7f1251`）。与 PR #19 head 一致。相对 `origin/main...HEAD` 2 个提交：`c6e2a79` feat（`product/yx_cwb_a4`、测试、任务卡、审查包、作者日志、README），`b7f1251` docs（PR 链接与作者验证计数）。提交作者是 `1997deng-alt`（Co-authored-by Cursor）。
  - 变更文件（9）：`product/yx_cwb_a4/{__init__,candidates,gate,protocol}.py`、`product/tests/test_a4_signing_gate.py`、`docs/engineering/tasks/P7-A4.md`、`P7-A4-review-package.md`、`P7-A4-verification.txt`、README。`git diff --name-only origin/main...HEAD` **无 `contracts/`**，**无 `product/yx_cwb_a[123]`**。
  - 原始任务/设计：`docs/engineering/tasks/P7-A4.md`（AC-01..AC-04）、`P7-A4-review-package.md`、docs/119 §6 第 3 条（选定签名供应商候选，记录、不装客户机）、docs/116「未签名不得进入客户机」、README 客户安装另授权。PR：https://github.com/yxsj-tst/yx-color-workbench/pull/19
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查上下文 `cursor-review.p7-a4-signing-vendor-gate.r19`；作者上下文 `cursor-author.p7-a4-signing-vendor-gate`。审查者非作者；只读源码与测试。检出在独立 worktree `yx-color-workbench-p7-a4-review`（detached @ `b7f1251`）。变异在仓库外临时副本（`%TEMP%\a4mut-review` / `a4mut-review-m5b`，每项从干净的 `product/` 副本重做）执行。结束时仓库内 `product/yx_cwb_a4` 四个文件与 `product/tests/test_a4_signing_gate.py` 的 SHA-256 与开始时一致：

  | 文件 | SHA-256 |
  |---|---|
  | `product/yx_cwb_a4/__init__.py` | `1C1FFBEE080388AD45AAD20D073C12ECD7259885A3AE2701DA0F423DF2D56E86` |
  | `product/yx_cwb_a4/candidates.py` | `59597D43D10460975C579123AAA37BA2A74F9CA5CD37ED6F8876BE29BCBAB31E` |
  | `product/yx_cwb_a4/gate.py` | `CB7B59BF7A95955EE98726F2AEA448559F3DBA0A9FF37B2D84885CB8A233DD26` |
  | `product/yx_cwb_a4/protocol.py` | `C66D5309D77DD4070914286FE894A475AF6797C3024F788243B06FD567423537` |
  | `product/tests/test_a4_signing_gate.py` | `8125F717D5345E85087340141C8BCB7FF586DFFA2A07D053D5C0AA045C896C4D` |

  未改仓库产品代码；未启动 OBS/GPU/UI；未采购/装证；未合并、未写 QA/授权。本审查只新增审查记录、evidence JSON，并回写任务卡/审查包状态。
- 检查范围（AC符合性/实现正确性）：
  - AC-01..AC-04 与测试的对应及变异存活情况；
  - G1：`OWNER_SELECTED_VENDOR_ID is None`；`customer_install_authorized` / `purchase_authorized` / `signing_performed` 恒 false；`evaluate_customer_delivery` 在未选型时 `customer_delivery_allowed=false`；`assert_customer_artifact_allowed` 未选型必抛；
  - 越界扫描：`product/yx_cwb_a4` 无 `subprocess`/`socket`、无 OBS I/O、无购证/装证副作用。diff 无 `contracts/`、不改 A1–A3。源码与 README/任务卡均无 `isolation_pass=true` / 客户安装通过 / 已选定供应商宣称。
  - 已执行：`python -B -m unittest discover -s product/tests -p "test_a4_*.py" -v` → **Ran 4 tests in 0.000s / OK**。临时副本基线同样 4 OK。与作者 `P7-A4-verification.txt` 的 4 OK 数字一致；该文件是作者日志，不是本审查证据。未跑全产品套件（本刀是新包，不改既有产品模块）。
- 发现：

### AC-01..AC-04 对照

| AC | 实现是否符合 | 测试是否钉住（无假绿） | 结论 |
|---|---|---|---|
| AC-01 候选恰好 C01–C03；选型未完成；安装/采购/已签名旗标 false | 符合。`CANDIDATES` 三元；`OWNER_SELECTED_VENDOR_ID=None`；`selection_status` 三旗标字面量 false | **已钉。** M1（选型改成 C01）、M4（去掉 C03）、M5（`customer_install_authorized=True`）均被杀死 | 已钉 |
| AC-02 未选型时 evaluate 对 signed/unsigned 均拒绝交付 | 符合。未完成选型时 early return，`customer_delivery_allowed=false`，`reason=owner_selection_missing`；即便 `artifact_signed=True` 仍拒绝 | **已钉。** M2（未选型仍 `customer_delivery_allowed=True`）被 `test_evaluate_blocks_without_owner_selection` 杀死 | 已钉 |
| AC-03 assert 未选型对 signed/unsigned 均抛错 | 符合。`require_owner_selection()` 在 `OWNER_SELECTED_VENDOR_ID is None` 时抛 `ProtocolError`；函数标注 `NoReturn`，选型后仍有 belt raise 禁止客户安装 | **已钉。** M3（assert 直接 `return`）被 `test_assert_raises_without_owner_selection` 杀死 | 已钉 |
| AC-04 无购证/安装/OBS；无 isolation_pass / 客户安装通过宣称 | 符合。无 I/O；旗标恒 false；无 `isolation_pass` 字段或 true 宣称；任务卡/README 仍写另授权 | **客户安装旗标已钉（M5）。** 源码扫描无 isolation_pass / OBS 启动 | 已钉 |

### 变异检查汇总（临时副本）

审查包建议五项。每一项都从干净 `product/` 副本重做。临时副本基线与仓库内命令都是 4 OK。

| 状态 | 变异 |
|---|---|
| 被杀死 | **M1** `OWNER_SELECTED_VENDOR_ID="C01"`（`IsNone` / `owner_selection_complete` / evaluate `reason` 三处 FAIL；assert 仍因 belt 抛错故该用例仍绿，但整体已被杀）；**M2** `evaluate` 初始 `customer_delivery_allowed=True`（`test_evaluate_blocks_without_owner_selection`）；**M3** `assert_customer_artifact_allowed` 入口 `return`（`ProtocolError not raised`）；**M4** 去掉 C03（`CANDIDATE_IDS` 缺 C03 + `len(candidates)!=3`）；**M5** `selection_status` 的 `customer_install_authorized=True`（仅改 selection_status；`test_selection_status_refuses_customer_install`） |
| **存活** | **无**（审查包建议五项全部被杀死） |

- 修复复核与版本：**无**（首次独立审查，tip `b7f1251`）。无 blocker。
- 未检查/未测及原因：
  - 未采购证书、未安装、未代签、未启动 OBS、未做客户机安装（任务非目标 / G1）；
  - 未跑 `product/tests` 全套件；
  - 未查询远端 CI；
  - 未对「已选型后的 evaluate 成功支路」做运行时探针：当前 `OWNER_SELECTED_VENDOR_ID` 恒为 `None`，该支路不可达；实现上该支路仍保持 `customer_delivery_allowed=False`（`customer_install_not_authorized_in_a4`），与 G1 一致，不升 finding。
- 结论：**reviewed**（`open_findings=0`。AC-01..AC-04 符合；审查包建议变异全部被杀死；无 `contracts/`、不改 A1–A3；无假 isolation_pass / 客户安装 / 供应商已选定宣称）。本 review 为独立审查记录，**不代替 QA 与合并/发布授权**。未跑隔离 OBS，未签客户安装。
