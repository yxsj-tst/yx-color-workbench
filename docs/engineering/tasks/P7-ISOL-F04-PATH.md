# P7-ISOL-F04-PATH 案例机 F04 客户备份/恢复 B01–B06

状态：merged（PR #47 → `main` @ `81135ee`，2026-12-05）

- 用户/问题与可观察目标：在本机案例机上证明 docs/119 §2.1.4（A2 F04 `backup_restore_b01_b06`）：经 `RuntimeWritePath` + `WorkbenchUiBridge` 种子 grade → S5 备份与外置双哈希校验 → `RestoreSession` 恢复点与提交 → OBS pipe/scene 读回；B01–B06 负例以稳定 `negative_codes` 入证据。
- 范围与非目标：
  - 范围：OBS **30** portable；产品 S5 build/verify/restore + 案例机读回；A2 runbook F04 诚实 pass/fail；`isolation_pass=false`；F01–F03 证据自 summary 携带、F05 `not_run`。
  - 非目标：`isolation_pass=true`；F05 实操；签名/客户安装；改 `contracts/`；OBS 33；独立预览窗口（docs/90–92，非本刀 A2 F04）。
- 产品Gate/授权依据：docs/119 §2.1.4；README 下一优先 F04（客户备份/恢复）；F03 merged @ `034e9e6`。
- AC：
  - AC-01：隔离 portable OBS 30 启动；已有非本机 portable `obs64` 则拒绝。
  - AC-02：种子 grade：`WorkbenchUiBridge` + `RuntimeWritePath` commit 接受。
  - AC-03：`build_delivery_backup` + `verify_delivery_backup` 双哈希（包 SHA256 与外置 sidecar 一致）。
  - AC-04：`RestoreSession` begin/commit 后再次经运行时 commit；pipe query + scene filter 读回与恢复 hash 一致。
  - AC-05：B01–B06 负例探针写入 `negative_codes`（非空）；涵盖 required 诊断码集合。
  - AC-06：runbook 导出 F04 pass/fail + F01–F03 携带；F05 `not_run`；`isolation_pass=false`。
  - AC-07：无 `contracts/` 改动；portable CI + 产品单测绿。
- 分支/Issue/PR：`codex/p7-isol-f04-backup-restore` · https://github.com/yxsj-tst/yx-color-workbench/pull/47 · tip `94ede4c`；merge commit `81135ee`
- 合并/发布授权：已合并 PR #47 → `main`（`81135ee`，2026-12-05）；**不构成** `isolation_pass`；F05 仍 not_run（无签名/客户安装授权）。
- 作者测试：
  - 案例机：`python tools/run_p7_isol_f04_backup_restore_b01_b06.py --run f04a1` → `f04=pass`；`backup_sha256` 与 `negative_codes`（7 项含 B01–B06 所需码）见 `docs/engineering/evidence/p7-isol-f04-f04a1/summary.json`；`isolation_pass=false`；二进制包留存 `review/runtime-private/p7-isol-f04-f04a1/backup.yxcb`（证据目录仅 UTF-8 sidecar）。
  - 导出：`python tools/export_p7_isol_f04_result.py --summary docs/engineering/evidence/p7-isol-f04-f04a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --f02-summary docs/engineering/evidence/p7-isol-f02-q43a1/summary.json --f03-summary docs/engineering/evidence/p7-isol-f03-q45a1/summary.json --portable-ci-ok --windows-ci-ok` → `docs/engineering/evidence/P7-ISOL-F04-authorized-probe.json`（F01–F03 pass 携带，F04 pass，F05 `not_run`）。
  - 单测：`python -m unittest discover -s product/tests -p test_*.py` → **183** OK。
  - portable：`python -B tools/ci/run_checks.py --suite portable` → pass。
  - 限制：案例机 OBS 原生 pipe 本次仅一次 grade commit；client 漂移在 RestoreSession 内存完成，恢复后与种子 hash 一致故 OBS apply 跳过；B06 负例为 S5 会话探针非杀进程；未签/未装/F05/OBS33 未做。
- 独立review：`cursor-review.p7-isol-f04-path.r47`；reviewed tip `4a9b2ab`；`P7-ISOL-F04-PATH-independent-review.md`；evidence `P7-ISOL-F04-PATH-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p7-isol-f04-path.q47`；tip `e535a86`；`P7-ISOL-F04-PATH-qa.md`；evidence `P7-ISOL-F04-PATH-qa.json`；decision=pass，`open_findings=0`；案例机独立复跑 `q47a1`（非仅读作者 `f04a1`）；probe 重导出自 `q47a1` + F01–F03 summary（`release_sha=e535a86`）；审查 `P7-ISOL-F04-PATH-review.json` 未改。
- 未验证项与交接：F05；OBS33；签名/客户安装；P2 真机