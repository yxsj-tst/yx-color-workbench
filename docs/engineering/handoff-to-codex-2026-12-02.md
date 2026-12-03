# 交接给 Codex：F05 收尾与 F06 签收准备（2026-12-02）

## 一句话现状

P4 六包里 F01–F04 已有范围证据；**F05 实现达标但 T2 在本机不可复现**；F06 材料已备但被 F05 卡住。仓库在 `codex/f05-performance`，HEAD `0b98900`，工作树干净。

## 先读（按顺序）

1. `AGENTS.md`、`docs/engineering/README.md`
2. `docs/93-f05-measurement-card-proposal.md`（v4：B/C 绝对 0.1%，A 仅诊断）
3. `docs/100-f05-third-round-t2-unverifiable.md`（三轮 final5/6/7 数据与结论）
4. `docs/99-f05-card-v3-confirmation.md`、`docs/97`、`docs/98`
5. `docs/95-f06-consolidated-signoff.md`（签收材料）与 `docs/engineering/tasks/F05.md`、`F06.md`
6. 工具：`tools/run_f05_performance.py`、`tools/verify_f05_performance.py`、`tools/f05_measure_probe.cpp`

## 不要做

- 不要改 `docs/93` 的任何阈值（0.1% / 1.0 ms / 1.5 ms / 120-200 ms / 25-60% / 50 MB）。
- 不要在这台开发桌面上再刷 T2 然后报"通过"——三轮已证明读数不可复现，失败档位随机迁移。
- 不要伪造数字、不要用 OBS `lagged` 计数替代逐帧间隔判据、不要把 `final4`（混二进制）当证据。
- 不要在没有负责人授权的情况下宣布 P4 通过或签收；签收栏只能负责人填。
- 不要提交 `review/runtime-private/`（被 .gitignore 排除），也不要提交任何私有录像/宿主。

## 任务 A（首选）：在干净机器上补一轮 T2

前提：一台空闲机器（无 IDE/浏览器/后台更新），Windows + 同一 OBS 30.0.0 / 33.0.3 便携宿主 + RTX 级别 GPU。

步骤：

1. 复制仓库与需要的私有资产（`review/runtime-private` 里的两个宿主、SDK、effect）；或按 `docs/92`/`docs/97` 说明重建环境。
2. 构建探针：`./tools/build_f05_measure_probe.ps1`；确认 SHA-256 与 `docs/95` §1 的 `729bd3b0…` 一致，不一致就记录新哈希，不要沿用旧结论。
3. 跑六档（每档 60 s 预热 + 600 s 正式段，单进程冷启动）：
   ```powershell
   python tools/run_f05_performance.py --run final8 --versions 30 --profiles A --warmup 60 --measure 600 --preview-mode display
   （B、C 同理，再 33 的 A、B、C）
   python tools/verify_f05_performance.py --run final8 --versions 30,33
   ```
   注意：单条命令约 12 分钟，工具前台 10 分钟上限，超时会转后台；必须等每档结束再跑下一档；同时只允许一个 `obs64.exe`。
4. 结果处理：
   - `failures=0` → 写 `docs/101-f05-clean-machine-t2.md`（机器/驱动/GPU、六档数字、与 final6 对比），更新 `docs/engineering/tasks/F05.md` 状态为 `review`，提交。
   - 仍失败 → 保留证据，如实写"T2 未通过"，不要重跑到过为止；把失败档与数值写进同一文档。
5. 完成后把 `docs/95` §5 的"F05 只有一轮干净数据"更新为实际轮次，并更新 §1 的证据哈希。

## 任务 B（若负责人选择接受限定）：把限制写进签收材料

1. 在 `docs/95` §5 增加一条明确措辞：F05 记为「实现达标（预览 0.21–0.45 ms、CPU ≤16%、内存 ±8 MB）、T2 在本机不可复现（三轮失败档位迁移）」，并注明这是签收前提。
2. 同步 `docs/engineering/tasks/F05.md` 状态与 `docs/95` 的 F05 行，不改其他指标。
3. 不要代签；签收栏保持空白，等负责人填写。

## 交付要求

- 分支从 `codex/f05-performance` 切出（如 `codex/f05-clean-machine`），只提交本任务文件。
- 提交信息用英文 conventional commit；提交前跑 `git diff --check`。
- 报告里必须给：实际命令、原始输出行、六档数字、证据目录、提交 hash、**仍未覆盖项**。

## 已知环境坑（省时间）

- 统计探针必须 `timeBeginPeriod(1)` 且用 `obs_get_video_frame_time` 纳秒差算帧间隔；用墙钟会造出假掉帧（历史 run `p1` 就是这么废的）。
- 预览档用进程内 `obs_display`（不读回）；读回路径 p99 21–24 ms，永远过不了 1.5 ms。
- 窗口/探针清理：跑完确认没有残留 `obs64.exe`、`f04-preview-window.exe`。
- `final4` 的 30 档混过二进制，校验器现在会判 INCOMPLETE，别拿它当对照。
