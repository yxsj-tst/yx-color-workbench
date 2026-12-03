# P7-S2 QA

- 版本commit/产物hash、环境：`f6d229f72f15ed16f4bb91316c57b046c73433cb`；基线 `origin/main`=`9bfeb6671a44bf21a871e00ca1e799053c17f79c`；Windows 10；Python 3.12.10。
- 执行者/独立性：独立 QA；不是作者，也不是独立 reviewer `922289d1`。未修改产品代码或测试，未启动 OBS，未写 evidence JSON，未推送。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 校验合法 `grade_state.v0`；拒绝缺字段、未知键、非法范围；内容哈希稳定且内容敏感 | `test_s2_grade_state.py` 通过；中性状态 golden SHA-256 为 `38579b7f006db86e4c972a24e4504e113a868b5d367d60644329aec66713f191`，revision 不参与哈希，内容变化会改变哈希 | pass |
| AC-02 | 中性 Rec.709 对 `[0,1]` RGB 保持 1e-6 identity；非有限像素拒绝；越界受 SDR 夹取 | identity、NaN/Inf/bool 拒绝及越界路径测试通过 | pass |
| AC-03 | 一级、CDL、LUT 混合与固定顺序符合钉住公式；LUT disabled 或 intensity=0 为 noop | gamma/gain/black/white、exposure/contrast/WB/saturation、CDL、LUT 0/0.5/1 与顺序测试全部通过 | pass |
| AC-04 | 输出落在 `[output.black, output.white] ∩ [0,1]`；softclip 高低侧为膝部且不越界；命名键稳定且产品自有 | 高低侧 softclip、硬夹取差异、极端输入边界测试通过；额外探针对 3 组 black/white/softclip 和越界像素验证有限且不越界；键精确为 `yx_cwb.*` | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`f6d229f72f15ed16f4bb91316c57b046c73433cb`。
  - `git diff --name-only origin/main...HEAD`：13 个文件；无 `contracts/` 路径，无 OBS 宿主/运行时接线文件。
  - `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v`：Ran 19，OK。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 57，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；CI 单测 29 OK，其余 portable 向量/契约检查全部通过。
  - `git diff --check origin/main...HEAD`：pass。
- 正常/异常/回归、兼容、恢复/隐私检查范围：覆盖中性与非中性正常路径、非法状态与非有限像素、softclip 上下界、合法极端状态溢出防护、内容哈希 golden、S1+S2 产品回归和 portable CI。此切片无持久化、恢复或外部数据 I/O；未发现隐私影响。
- 未测及原因/缺陷关联：按约束未启动 OBS，未做 GPU、OBS 宿主、真机、LUT 文件 I/O 或 S1 哈希联调；这些均为任务非目标。可选 windows suite 与 `merge_preflight --pr 6` 未运行；前者不用于本次纯逻辑验收，后者预期被合并授权 gate 阻断且不影响 AC 判定。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**，AC-01..AC-04 均通过；仅确认本任务纯逻辑切片质量，不代表 OBS/GPU/真机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
