# 余下全部工作交接（给 Codex）· 2026-12-02

本文件是**完整交接**：从当前分支状态到 P4 签收、再到 P5–P7 的入口。接手者按第 3 节队列逐项推进，不要跳项。

## 0. 版本锚点

| 项 | 值 |
|---|---|
| 工作区 | `D:\Users\Administrator\Desktop\调色台\yx-color-workbench`（活跃检出） |
| 分支 | `codex/f05-performance`，HEAD `6ad705b`，工作树干净 |
| 与 main 差 | **23 个提交未合并**；`main` 仍停在 `9c1ff21` |
| 远端 | `github.com/yxsj-tst/yx-color-workbench`（私有）；origin 已有 `codex/eng-001-*`、`codex/eng-002-*`、`codex/f04-*`，**f05 分支尚未推送** |
| 第二检出 | `D:\Users\Administrator\Documents\yx-color-workbench`（F01–F03 证据的产出地，工具同源、二进制同哈希） |
| 证据目录 | `review/runtime-private/`（被 .gitignore 排除，不入库） |
| 知识库 | `C:\Users\Administrator\Documents\Obsidian Vault\06-Projects\yx-color-workbench.md`（项目笔记）与 `07-YX-Color-Workbench/`（并入的规划库） |

## 1. 必读（按顺序）

1. `AGENTS.md`、`docs/engineering/README.md`、`review.md`、`testing.md`
2. `docs/82-p4-finite-closeout-review.md`（六包定义）
3. `docs/93`（测量卡 v4）、`docs/95`（F06 签收材料）、`docs/96`–`docs/100`（F05 三轮）
4. `docs/90`–`docs/92`（F04）、`docs/83`–`docs/89`（F01–F03）
5. `docs/engineering/tasks/F05.md`、`F06.md`、`F04-self-review.md`、`independent-review-F04-F06.md`
6. `docs/engineering/handoff-to-codex-2026-12-02.md`（F05 专项交接）

## 2. 现状矩阵

| 阶段 | 状态 | 证据 | 阻塞 |
|---|---|---|---|
| P0 产品范围 | 已确认 | `docs/01`、`docs/24` 等 | — |
| P1 现场流程 | 流程级完成 | `docs/02`、`28` | — |
| P2 色彩契约 | **未关闭** | 合成向量通过，HLG/S-Log 矩阵有数学证据 | 无真实相机/采集卡链路证据 |
| P3 领域契约 | 四份冻结 | `contracts/*.json` | — |
| P4 六包 | **F01–F04 有证据；F05 blocked；F06 待签** | 见下 | T2 环境问题 + 负责人签字 |
| — F01 | 范围内证据齐备 | `review/f01-*` | 待 F06 统一签收 |
| — F02 | 范围内证据齐备 | `review/f02-0[12]-*` | 待 F06 |
| — F03 | 双版本通过 | `verify_f03_runtime_evidence --run r3`、`...regression --run f3` | 待 F06 |
| — F04 | 有条件可签 | `docs/91`/`92`，run `w7`/`n7` | OBS 被强杀、缺日志/哈希，未补 |
| — F05 | **blocked** | `docs/100`：三轮失败档位随机迁移 | 本机 T2 不可复现 |
| — F06 | 材料已备、被 F05 卡住 | `docs/95`（HEAD `780f09e` 链） | F05 结论 + 负责人签字 |
| P5 工作台规格 | 未开始 | — | P4 签收 |
| P6 交付规格 | 未开始 | — | P5 |
| P7 实现批准 | 未开始 | — | 负责人批准 |
| ENG-001/002 | 作者完成、未合并 | 本地 + 云 CI 通过（`df84691` 5/5） | 分支保护不可用（私有套餐）；无独立 review/QA |
| 发布流水线 | 未建 | — | P6/P7 |

## 3. 工作队列（严格按顺序，不跳项）

### W1 · F05 收尾（最高优先，二选一，由负责人定）

**W1a 干净机器重测**（推荐）
- 前置：一台空闲机器 + 隔离 OBS 30.0.0 / 33.0.3 便携宿主 + 同级别 GPU。
- 步骤：构建探针 → `run_f05_performance.py --run final8 --versions 30,33 --profiles A/B/C --warmup 60 --measure 600 --preview-mode display` → `verify_f05_performance.py`。
- 完成：写出 `docs/101-f05-clean-machine-t2.md`（机器/驱动/GPU、六档数字、与 final6 对比）；F05 任务卡状态改为 `review`。
- 注意：一轮不通过就如实记录，**不许重跑到过为止**。

**W1b 负责人接受限定签收**
- 在 `docs/95` §5 写死：「F05 实现达标（预览 0.21–0.45 ms、CPU ≤16%、内存 ±8 MB），T2 在本机不可复现（三轮失败档位迁移）」。
- 同步 `F05.md` 状态与 `docs/95` §2 的 F05 行；**不代签**。

### W2 · F06 签收（依赖 W1）
- 现状：`docs/95` 已含版本链、原文输出、三次改卡披露；签收栏空。
- 要做：按 W1 结论更新 §5；请负责人逐包填写（F01–F05 + P4）；签字后把结果作为新文档或 §7 更新提交，**不修改历史证据**。
- 可选：再做一轮独立审查（前两轮均由独立上下文执行，第二轮结论"有条件/不可签"的问题已修）。

### W3 · 版本与合并治理（P4 签收后立即做）
- 把 `codex/f05-performance`（23 个提交）拆成可审的 PR：建议按 `ENG-001 → ENG-002 → F04 → F05` 顺序，或至少一个大 PR + 变更说明。
- 推送前：`git diff --check`、跑一次 `python -B -m unittest discover -s tools -p test_preview_frame_model.py`、核对二进制哈希与 `docs/95` §1。
- 合并授权、分支保护（需付费套餐才能启用）、CI 状态以负责人决定为准；脚本不得自行合并。
- 不得把 `review/runtime-private/` 推上去。

### W4 · F04 补强（可选，时间允许再做）
- n7 的 10 次 OBS 全被强杀（exit 1），缺 OBS 日志与产物哈希；补一轮用 WM_CLOSE 正常退出、保留 `obs.log`、记录 source/DLL 哈希，写 `docs/102`。
- 不补也能签，但要在 F06 材料里保持"有条件"。

### W5 · P2 真实相机链路（需硬件排期）
- 目标：`Sony HDMI → Magewell → OBS` 的真实 HLG/S-Log 证据，替换合成色源。
- 需要：相机（A7 III/IV/S、FX3/30 等）、采集卡、隔离宿主、现场 SOP 脚本。
- 出口：真实输入解释、中性起点、SDR 映射的数值与图像证据；不得用合成向量冒充。
- 在此之前 **P2 不算关闭**，F05 结论也不覆盖真实输入。

### W6 · P5–P7（P4 签收后）
- P5：调色台信息架构与交互规格（可参考并入 Obsidian 知识库的 27 号 P5 草案，但旧项目界面不继承）。
- P6：交付/安装/回滚/备份规格。
- P7：实现批准；未批准前不写产品代码。

### W7 · 仓库与知识库卫生
- 两份检出（Desktop / Documents）长期并行，已造成证据路径分裂；建议合并为一份或在 README 写明哪份是权威。
- 每次阶段结论同步到 Obsidian 项目笔记（`06-Projects/yx-color-workbench.md`）与 `00-Index.md`。
- README 的阶段描述要与 `docs/` 最新编号一致。

### W8 · JYYS 结构观察驱动的优化（2026-12-03 已落文档）
- 已写入：`docs/108-p5-mvp-vs-jyys-diff.md`、`docs/109-optimization-plan-from-jyys-2026-12-03.md`、`docs/adr/0007-preview-shared-texture-transport.md`（proposed）。
- 知识库：`08-Reference-Research/jyys-color-studio-structure-notes-2026-12-03.md`。
- 负责人需确认 docs/108 的「明确不做」与 ADR 0007；**不**因此跳过 W1/W2 签收，**不**提前写产品代码。

## 4. 统一规矩

1. **证据优先**：所有结论必须能由保留的原始数据复算；不接受"看起来没问题"。
2. **阈值不动**：`docs/93` 的 0.1% / 1.0 ms / 1.5 ms / 120-200 ms / 25-60% / 50 MB 不得改；要改必须重新提案并留历史。
3. **隔离**：只用 `review/runtime-private` 的便携宿主；不 attach 客户 OBS、不动 `contracts/`。
4. **不代签**：签收栏、P4 通过、发布，全部由负责人决定。
5. **提交规范**：英文 conventional commit；只提交本任务文件；不提交私有资产；提交前 `git diff --check`。
6. **失败留档**：新 run tag，不覆盖旧目录；失败项如实写进文档。
7. **一次一个任务**：不要在一个分支里混 W1 和 W5。

## 5. 交付报告模板

```text
任务：W?（一句话）
做了什么：命令 + 关键改动
原始输出：<粘贴 3–10 行关键输出>
证据：run tag / 文件路径 / 哈希
结论：通过 / 失败 / 未验证（逐项）
未覆盖：<列出>
提交：<hash>（分支）
```

## 6. 已知坑（省时间）

- 统计探针必须 `timeBeginPeriod(1)`，帧间隔用 `obs_get_video_frame_time` 纳秒差；墙钟会造假掉帧（历史 `p1`）。
- 预览必须走进程内 `obs_display`；CPU 读回 p99 21–24 ms，永远过不了 1.5 ms。
- 单档约 12 分钟，前台 10 分钟会转后台；同时只允许一个 `obs64.exe`；跑完清理 `obs64.exe` 与 `f04-preview-window.exe`。
- `final4` 的 30 档混过二进制，校验器判 INCOMPLETE，不能当对照。
- 两台机器上的 OBS exe 哈希不同是版本差异正常现象；probe/effect/window 哈希必须同轮一致。
- 本机（RTX 5060 Ti）在跑测时若有 IDE/浏览器负载，T2 必然抖动——这是三轮实测结论，不是产品问题。

## 7. 需要负责人先定的三件事

1. W1 走 a（换机器）还是 b（接受限定）。
2. 谁来签 F06 签收栏（只能是负责人本人）。
3. P2 的相机/采集卡排期，以及是否允许先用现有 SDR 现场录像做替代性证据（不能替代真实 HLG）。
