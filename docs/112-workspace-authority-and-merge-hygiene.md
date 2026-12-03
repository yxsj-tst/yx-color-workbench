# 工作区权威与合并卫生（O2）

2026-12-03。落实 docs/109 O2；不执行推送/合并/安装。

## 1. 权威检出

| 角色 | 路径 | 说明 |
|---|---|---|
| **权威工作区** | `D:\Users\Administrator\Desktop\调色台\yx-color-workbench` | 日常开发与文档以这里为准 |
| 历史证据检出 | `D:\Users\Administrator\Documents\yx-color-workbench` | F01–F03 原始跑数产出地；只读归档，不再开新功能分支 |
| 私有证据 | 各检出下 `review/runtime-private/` | gitignore；不得推送 |
| 知识库 | `D:\Users\Administrator\Desktop\调色台\yx-color-knowledge-base` | 规划/参考；工程结论以 workbench `docs/` 为准 |

新任务只在权威检出开 `codex/<任务>-<主题>` 分支。

## 2. 分支快照（记录当日）

权威检出当日观察到：

| 分支 | 备注 |
|---|---|
| `main` | `9c1ff21`，与 origin/main 对齐 |
| `codex/f05-clean-machine` | 当日检出分支；含 F06 限定接受等提交；**另有未提交的 P4/P5 优化文档改动** |
| `codex/f05-performance` | 完整交接起点之一 |
| `codex/f04-minimal-preview` | 已推送；本地 ahead |
| `codex/eng-001-*` / `eng-002-*` | 已推送 |

Documents 检出停在 `codex/eng-002-merge-preflight`。

## 3. 建议合并顺序（负责人授权后）

不自动合并。建议审阅顺序：

1. ENG-001 → ENG-002（已有远端分支）  
2. F04 相关  
3. F05 / F06 文档与测量（含本轮 docs/95 签收与 108–112）  
4. 快进或 PR 合入 `main`

每步：`git diff --check`、相关单测、对照 docs/95 二进制哈希；走 [merge-preflight](engineering/merge-preflight.md) 若走 PR。

## 4. Documents 归档动作（建议）

1. 在 Documents 根放只读说明（或本文件副本指针），写明「勿开发」。  
2. 确认 `review/runtime-private` 证据仍可读；权威侧工具能按哈希复核 F03。  
3. 归档完成前不要删除 Documents 检出。

## 5. 本轮未做

- 未 `git commit` / `push` / 开 PR / merge  
- 未改 `contracts/`  
- 未启动 OBS / 未装客户机  
