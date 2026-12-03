# P7-S2 review

- 对象commit或patch摘要/原始任务与设计：
  - 分支 `codex/p7-s2-grade-state`，tip `e71a972cff72f911618c379d890a5fddcd38b2d4`（基线 `origin/main`；两个提交：`3fe6898` feat、`e71a972` docs）。
  - diff（`origin/main...HEAD`）：11 个文件，+561/-5。内容为 `product/yx_cwb_s2/*`（6 个文件）、`product/tests/test_s2_{apply,grade_state}.py`、`docs/engineering/tasks/P7-S2.md`、`P7-S2-verification.txt`、README 与 `P7-S1.md` 状态行。`contracts/` 无改动（已核对 `git diff --name-only`）。
  - 原始任务：`docs/engineering/tasks/P7-S2.md`（AC-01…AC-04）；设计/授权：docs/119 §1 S2、影调默认 CDL（docs/110 / docs/114）。
  - 工作区另有未跟踪 `P7-S2-review-package.md`（由父 agent 提交，未纳入 diff）。
- 执行者/上下文/独立性（self_review或independent）：**independent**。审查者不是作者，未实现产品功能，未修改产品代码、测试或契约；未启动 OBS；未推送；未生成 evidence JSON。
- 检查范围（AC符合性/实现正确性）：
  - 逐行阅读 `product/yx_cwb_s2/*` 与 `test_s2_*.py`。
  - 运行 `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v` → **Ran 10, OK**（本机复现）。
  - 在临时副本（仓库外，已删除）做 20 个变异测试，并用脚本探测边界输入。
  - 范围边界 grep：`yx_cwb_s2` 只导入 `copy/hashlib/json/math/typing`，无文件、网络、子进程或 OBS 调用；无 UI、GPU、LUT 文件 I/O。
  - 范围外项经核对**没有问题**：
    - 无静默 Log/HLG 推断：`INPUT_PROFILES = {unconfirmed, rec709_sdr}`，`hlg_guess` 被拒绝；`unconfirmed` 跳过输入整形，有测试，变异“永不旁路”被杀。
    - 具名键均为 `yx_cwb.*`，不含竞品名；变异“加入 hostcontrol 键”被杀。
    - `content_hash` 先 `validate` 规范化，再删除 `revision`，用 `sort_keys` 和紧凑分隔符序列化；“hash 含 revision”被杀。

## AC 对照

| AC | 要求 | 实现 | 测试钉住 | 结论 |
|---|---|---|---|---|
| AC-01 | 合法 `grade_state.v0` 通过并得稳定内容哈希；缺字段/未知键/非法范围拒绝 | 基本满足：`exact_fields` 严格键集，范围检查，哈希不含 revision | **部分**。缺字段/多字段/3 个范围例有测；哈希只测“revision 不同则哈希相同”和长度 64。变异“哈希恒为 `0`*64”**存活**。无非中性状态的哈希敏感性或金值。变异“删除 schema 检查”“删除 exposure 范围”“bool 当数字”均存活。 | **未钉牢（B-3）**；另有 M-2（`TypeError`） |
| AC-02 | 中性 Rec.709 状态与**任意** RGB 样本，输出与输入在 1e-6 内一致 | 仅对 [0,1] 内样本成立。输入阶段 `max(0,x)`，输出阶段夹取 [0,1]：`[1.5,-0.2,2.0]` → `[1.0,0.0,1.0]`；`nan`/`inf` → 0.0 | 4 个样本，全部在 [0,1]；`unconfirmed` 测例也只用 [0,1] 样本 | **措辞与实现不符（M-1）** |
| AC-03 | CDL/一级非中性参数，结果符合约定公式（测例钉住）；LUT off 或 intensity=0 不改变像素 | 公式合理；LUT noop 成立 | **多数未钉**。已钉：slope/offset（仅 R 通道）、power、exposure。**存活变异**：忽略 `cdl.saturation`、`primary.saturation`、`contrast`、`wb`、输入 `gamma`/`gain`/`black`/`white`、LUT 占位混合（`enabled=true,intensity>0` 无任何效果测例）、负值 pow 分支（改成返回 0.0）。LUT noop 测例只覆盖 noop 方向，不证明 enabled 时有效 | **false green（B-1）** |
| AC-04 | 输出 `black/white/softclip` 后像素落在约定 SDR 区间；命名键稳定且不含竞品键名 | 命名键：满足。限幅：`softclip=0` 时夹取 [black,white]；`softclip>0` 时范围变为 **[black−soft, white+soft]**，可超出 `output.white`（见 B-2） | 命名键有精确元组断言（好）。限幅只测 high 侧：变异“softclip 整体忽略”“softclip 下膝忽略”“`output.black` 下限忽略”均**存活**；软削波测例用 `white=0.9, soft=0.1` 只断言 `<=1.0`，刚好掩盖越界 | **未钉牢且语义存疑（B-2）** |

## 发现

严重度：Blocker（阻断 reviewed）/ Major / Minor。共 **3 个 Blocker，3 个 Major，3 个 Minor**。

### Blockers

**B-1　AC-03 公式只有少数项被测钉住，其余为 false green**
- 位置：`product/tests/test_s2_apply.py`（全文件）对应 `product/yx_cwb_s2/apply.py` L43–L86。
- 复现：在临时副本中把以下任一处改掉，10 个 S2 测试仍全绿：`cdl.saturation` 的 `_sat`（L77）、`primary.saturation`（L68）、`contrast`（L67）、`wb_r`（L59）、输入 `1/gamma`（L53）、`gain`、`black/white` 的 `span`、LUT 混合行（L86）、`_pow_safe` 负值分支（L33）。
- 影响：任务卡声称“测例钉住约定公式”，实际约一半参数没有任何数值断言。回归或手误不会被发现，后续 OBS 接线会把这些公式当作已验证。同时没有任何测试固定“技术顺序：输入 → 一级 → CDL → LUT → 输出”。
- 修复建议：为每个参数各加至少一条手算金值（含 WB、对比度、两处饱和、gamma/gain/black/white、LUT enabled 且 intensity=1 与 0.5、CDL 负值输入）；加一条顺序敏感用例（例如同时设曝光与 CDL offset，断言先后结果）。

**B-2　`softclip>0` 使输出越出 `[output.black, output.white]`，AC-04 测试因取值巧合而通过**
- 位置：`apply.py` L95–L102。
- 复现：neutral + `primary.exposure_ev=8` + `output.softclip=1.0`，输入 `[1.0,0,0]` → `[2.0, 0.0, 0.0]`；`white=0.9, soft=0.5` 输入 5 → `1.3999`。上限是 `white+soft`，下限是 `black−soft`，不是 `output.white/black`。
- 影响：AC-04 要求像素落在约定 SDR 区间。当前语义下，`softclip` 滑块一旦大于 0，输出就会超出 0–1（中性状态 `white=1`），与“SDR 输出限幅”相反。目前也没有任何文档说明 `[white, white+soft]` 是合法区间。测例 `white=0.9, soft=0.1` 的上限刚好是 1.0，所以通过。
- 修复建议：由负责人/作者明确 softclip 语义。如果预期是在 `white` 以内的膝部压缩，就改为输出始终 ≤ `output.white`、≥ `output.black`；如果预期“超出 white 是设计”，就必须在任务卡写明区间，并用 `white=1.0, soft>0` 与低侧用例钉住上下界、单调性、连续性。无论选哪种，都要补测 `output.black` 下限和 softclip 低侧。

**B-3　AC-01 “稳定内容哈希”未被钉住，“哈希恒为常数”的变异存活**
- 位置：`test_s2_grade_state.py` L24–L32；`grade_state.py` L137–L143。
- 复现：把 `content_hash` 的返回值改成 `"0"*64`，全部测试通过。
- 影响：现有测试只证明“revision 不同则哈希相同”，不证明哈希随内容变化、也不证明格式稳定。该哈希将用于 OBS 键 `yx_cwb.grade_state_sha256` 及 S1 联调，是 AC-01 的核心交付物。
- 修复建议：加入（a）改动 `cdl.slope`、`lut.enabled`、`input.profile` 等任一字段后哈希改变；（b）中性状态的金值哈希（跨平台/跨版本稳定性）；（c）`1` 与 `1.0` 同值同哈希（已由规范化实现，可作为回归）。

### Major

**M-1　AC-02 写的是“任意 RGB 样本”，实现只对 [0,1] 内样本为 identity**
- 位置：`apply.py` L52（`max(0.0, x)`）、L102（输出夹取）。
- 复现：`[1.5,-0.2,2.0]` → `[1.0,0.0,1.0]`；`nan` → 0.0，`inf` → 1.0。
- 影响：夹取对 SDR 限幅可能是设计意图，但与 AC 文字冲突；测试避开了越界样本。同时 `_as_pixels` 对 NaN/Inf 不拒绝，会静默变成黑/白。
- 建议：把 AC-02 收窄为“[0,1] 内样本”并写明夹取是预期，或让中性路径对范围外样本不夹取；补一条越界与 NaN 的明确断言（拒绝或夹取，二选一）。

**M-2　校验可抛出非 `ProtocolError` 的异常**
- 位置：`grade_state.py` L66（`inp["profile"] in INPUT_PROFILES`）。
- 复现：`input.profile = []`（或任意不可哈希值）→ `TypeError: unhashable type: 'list'`，不是 `ProtocolError`。
- 影响：AC-01 要求“拒绝”；调用方若按 `ProtocolError` 处理，会被畸形 JSON 打崩。
- 建议：先 `require(type(profile) is str, ...)`；补一条非字符串 profile 的拒绝测例。

**M-3　合法状态下 `apply` 可抛出 `OverflowError`，或把溢出静默变为黑**
- 位置：`apply.py` L30–L34、L76；`grade_state.py` 对 CDL/gain/offset 等无上界。
- 复现：`cdl.power=[1e6,1,1]`，输入 1.5 → `OverflowError: (34, 'Result too large')`。`input.gain=1e308` 加 `exposure_ev=8` → 输出全 0（inf−inf=nan 经夹取变 0），无报错。
- 影响：滤镜热路径可能因合法 `grade_state` 抛异常；或无声输出黑帧。
- 建议：给 `slope/offset/power/gain/gamma/input.black/white/output.*` 设定合理上限并在校验中拒绝；`apply` 内对非有限结果明确处理（拒绝或夹取），并补测。

### Minor

- **m-1**　`content_hash`：`-0.0` 与 `0.0` 序列化不同（`"-0.0"` vs `"0.0"`），内容等价但哈希不同。建议规范化负零后再哈希。
- **m-2**　`docs/engineering/tasks/P7-S2-verification.txt` 的输出只列出 9 行 `ok`，缺少 `test_cdl_slope_offset_power`，却写“Ran 10 tests”；与本机复现的 10 项不一致（疑似手工截取）。建议用完整原始输出替换。
- **m-3**　`_as_pixels` 接受布尔值和可转 float 的字符串以外的类型时抛 `ValueError`；`True/False` 被当作 1/0。输入类型检查不严格。同时 `input.black/white/output.*/offset` 无任何数值范围，建议并入 M-3 一并收紧。

## 未列为发现的观察

- `unconfirmed` 只绕过**输入整形**；一级、CDL、LUT、输出仍会执行。这与任务卡“技术转换旁路”相符，不是静默推断。
- `neutral_grade_state()` 给的是 `rec709_sdr`，而不是 `unconfirmed`。这是工厂默认值，不构成对 Log/HLG 的猜测；是否应默认 `unconfirmed` 属产品选择，不阻断。
- LUT 的“强度占位”是固定的 0.92 对比度缩放，符合 PR 的“占位”表述，不是文件 I/O。当前只适合作占位，不得宣称为 LUT 功能。
- 作者未宣称 G2 宿主、HLG/Log 真机通过，任务卡 `未验证项` 已写明无 OBS/GPU/LUT 文件。

## 修复复核与版本

- 复核版本：`e71a972cff72f911618c379d890a5fddcd38b2d4`（首次独立审查）。
- 无修复复核。作者修复后需在新 tip 上重审 B-1、B-2、B-3，并复跑变异测试（上文 20 个变异中存活 15 个，修复后应基本被杀）。

## 未检查/未测及原因

- 未启动 OBS，未做真机/宿主验证，未跑 GPU 路径（范围外且被禁止）。
- 未执行全产品套件（任务卡称 48 OK），只执行了要求的 `test_s2_*.py`。
- 未审查 docs/119 §7 的授权文本，也未检查 S1 的 `set_grade_state` 哈希与本模块哈希的一致性（任务卡已声明留待后续 PR）。
- 未做性能与大分辨率评估（纯 Python 列表实现，不代表滤镜热路径性能）。

## 结论

**changes_requested**

3 个 Blocker（B-1 AC-03 公式测例不足、B-2 softclip 越出 SDR 区间且测例掩盖、B-3 内容哈希未被钉住）和 3 个 Major 须先处理。

本记录是独立审查（`independent`）的结论，**不代替 QA，也不代替合并/发布授权**。QA 记录与合并授权仍为 pending。


## 修复复核

- 复核版本：`73f5dba8b8e84c411768287b734fa4ba3b614681`（`git rev-parse HEAD` 已确认；在 `e71a972` 之上新增 `fix(s2): pin grade formulas, softclip bounds, and content hash`）。
- 复核者：同一独立审查者，角色仍为 **independent**；未改动产品代码、测试或契约，未推送，未生成 evidence JSON，未启动 OBS。`contracts/` 仍无改动。
- 本机 `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v` → **Ran 16, OK**（作者的 `P7-S2-verification.txt` 列出同样 16 项，m-2 关闭）。
- 变异复核方法：在仓库外临时目录从 git 对象导出两个版本，逐个变异并以 unittest 退出码判定（先确认未变异版本通过）。另做 2 万组随机合法状态的范围/单调性探测。
- **更正**：上一轮变异统计用的是对输出文本的不区分大小写匹配，`OK` 会被 traceback 里的 `look` 等词误判。按退出码重跑 `e71a972`：22 个变异中 **18 个存活**，不是 15/20；方向与结论不变。

### 逐项结果

| 编号 | 复核结果 | 证据 |
|---|---|---|
| B-1 AC-03 公式未钉牢 | **pass** | 新增 `test_cdl_slope_offset_power_and_sat`、`test_primary_exposure_contrast_wb_sat`、`test_input_gamma_gain_black_white`、`test_lut_enabled_blends_and_noop_paths`、`test_cdl_negative_pow_keeps_sign`、`test_pipeline_order_input_before_cdl`。原先存活的 cdl/primary 饱和、contrast、WB（R、B）、gamma、gain、input black/white、LUT 混合（无效果、仅满强度）、LUT enabled、负值 pow、unconfirmed 旁路等 14 个变异，现在全部被杀。 |
| B-2 softclip 越界与测例掩盖 | **pass（边界）／partial（曲线）** | 语义已在 AC-04 写明：输出落在 `[output.black, output.white] ∩ [0,1]`，且校验要求 `softclip <= white-black`，`black/white` 限制在 [0,1]。2 万组随机合法状态下像素全部在 `[black, white]` 内且有限；软削波在 `softclip == span`（两个膝重叠）时仍单调。任一侧的单独夹取变异、或夹取+软膝同时删除的组合变异都被杀，说明上下界被钉住。**但** `softclip` 曲线本身没有测例：同时删除两个软膝（只剩硬夹取），16 个测试仍全绿；单独把膝改成常数、或把膝起点改成 `hi` 也都存活。见下文 R-2。 |
| B-3 内容哈希未钉住 | **pass** | 新增 `NEUTRAL_HASH` 金值、`test_hash_changes_with_content`（slope、lut.enabled、profile、exposure 四个字段）、`test_int_float_and_neg_zero_normalize`（`1`/`1.0` 与 `-0.0`/`0.0` 同哈希，m-1 同时关闭）。“哈希恒为常数”“哈希含 revision”“不折叠负零”三个变异均被杀。 |
| M-1 AC-02 “任意样本” | **pass** | AC-02 已收窄为 [0,1] 内样本，越界样本受输出夹取；`_as_pixels` 现在只接受 list/tuple 与 int/float，拒绝 NaN/Inf、布尔值、字符串（已复现拒绝），`test_rejects_non_finite_pixels` 钉住。 |
| M-2 `TypeError` | **pass** | `input.profile` 先检查 `str`；`[]` 现在抛 `ProtocolError`，测例已加，去掉该检查的变异被杀。 |
| M-3 `OverflowError` / 静默黑帧 | **partial／fail（残留）** | 校验加了范围：`gain<=16`、`gamma∈(0,4]`、`contrast<=8`、`slope<=16`、`power<=8`、`offset∈[-1,1]`、输入/输出黑白在 [0,1]，上轮的 `power=1e6`、`gain=1e308` 现在被拒绝。**但**合法范围的组合仍会抛 `OverflowError`：`input.white=0.05, input.gamma=0.02, cdl.power=[8,1,1]`，输入 `[1,1,1]` → `OverflowError: (34, 'Result too large')`（该状态能通过校验并得到哈希）。随机合法状态探测也在不到 2 万次内命中同一异常。见 R-1。 |
| m-1 `-0.0` 哈希 | **pass** | 同 B-3。 |
| m-2 verification.txt 少一行 | **pass** | 已列出完整 16 项。 |
| m-3 像素类型宽松 | **pass** | 同 M-1。 |

### 残留问题

- **R-1（Major，M-3 残留）**：合法的 `grade_state` 在输入阶段 `x ** (1/gamma)` 与后续 `power` 叠加时仍可抛出非 `ProtocolError` 的 `OverflowError`。输入阶段 `(pixel-black)/span` 可达 `1/(white-black)`（最大 1e4 量级，因 white 下限仅为 `>black`），再叠 `1/gamma` 最大 100 次方。建议二选一：收紧下界（例如 `white-black >= 0.05`、`gamma >= 0.2`）并用上述极端组合做拒绝/通过测例；或在 `apply` 中显式捕获/限幅（`OverflowError`、非有限中间值），并补测。
- **R-2（Major，B-2 曲线部分）**：任务卡 AC-04 现称“softclip 为膝部渐近，不越出 black/white”，但没有任何测例会在 softclip 退化为硬夹取时失败。建议在 `black=0.1, white=0.9, softclip=0.3` 下断言：膝下点不变、膝内点严格低于 `white` 且单调、`hi` 处有手算金值；低侧对称。当前测例只断言范围，因此该 AC-04 子句仍是文档承诺而非受测事实。
- **R-3（Minor，延续）**：`schema` 检查、`exposure_ev` 范围、布尔值当数字三个校验分支仍无测例（删除后 16 个测试仍全绿）。属于 AC-01 的“非法输入拒绝”覆盖，建议顺手补三行断言；不阻断。
- **R-4（Minor）**：`test_rejects_bad_ranges_and_types` 里保留了 `("output","softclip",1.0)` 一行并用 `cases[:-1]` 跳过，注释“ok actually”是遗留；可清理，不影响结论。

### 复核结论

**changes_requested**（Blocker：**0**；残留 Major：**2**，即 R-1、R-2）。

B-1、B-3、M-1、M-2 及全部 Minor 已关闭；B-2 的边界/语义已修复，曲线测例仍缺；M-3 只修了单项极端值，组合溢出仍可复现。没有新的 Blocker，修完 R-1、R-2 后可在新 tip 上快速复核并转为 `reviewed`。

本复核仍是独立审查记录，**不代替 QA，也不代替合并/发布授权**。QA 记录与合并授权仍为 pending；未宣称任何 OBS/GPU/真机验证。

## 修复复核（二）：R-1 / R-2

- 复核版本：`9652cefd43e098dd226963f867ba781b3586924b`（`git rev-parse HEAD` 已确认；单个新提交 `fix(s2): harden apply overflow and pin softclip knee`）。只复核 R-1、R-2；`contracts/` 仍无改动。未推送，未生成 evidence JSON，未启动 OBS。
- `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v` → **Ran 18, OK**。
- 方法同前：仓库外临时目录从 git 对象导出，变异后以 unittest 退出码判定，先确认未变异版本通过；另对运行时行为做随机探测。

### 逐项结果

| 编号 | 复核结果 | 证据 |
|---|---|---|
| R-1 合法组合溢出 | **行为 pass／回归钉住 partial（残留 Major R-5）** | 行为：上轮复现状态（`white=0.05, gamma=0.02, power=[8,1,1]`）现在在校验阶段被拒绝（`gamma` 下界改为 0.1，`test_rejects_bad_ranges_and_types` 新增 0.02 与 `exposure_ev=9` 两行；把下界改回 `>0` 的变异被杀）。`apply` 新增 `_finite_work`（±1e6 限幅、非有限值归一）与 `_pow_safe` 的 `OverflowError` 捕获。5.9 万组随机合法状态（含 `white-black` 低至 1e-9、`5e-324`、各参数取上下界、`unconfirmed`）：**0 个异常，0 个像素越出 `[black,white]` 或非有限**；上限组合与极小 span 也返回有限值。**但**见 R-5：这两层防护没有任何测例钉住。 |
| R-2 softclip 曲线 | **pass（高侧）／低侧与曲线形状未钉（Minor R-6）** | 新增 `test_softclip_knee_differs_from_hard_clamp`（`white=1.0, soft=0.2`，输入 0.85：硬夹取为 0.85，软削波须低于它、高于 0.8、不超过 1.0）。上轮存活的“两个膝同时删除（退化为硬夹取）”“高侧膝改成常数 `hi`”“高侧膝起点改成 `hi`”“高侧指数常数改错”现在均被杀。 |

### 残留问题

- **R-5（Major，R-1 的回归钉住）**：`test_extreme_legal_state_does_not_overflow` 用 `white=0.1, gamma=0.1, power=[8,1,1], exposure=8`，该状态**即使没有任何防护也不会溢出**，所以测不到修复。同时去掉 `_finite_work` 与 `_pow_safe` 的捕获后，18 个测试仍全绿（rc=0）；单独去掉 `_finite_work` 两处防护中的一层，也都存活（两层互相冗余，且各自单独删除不被测试发现）。在两层都去掉的副本里，下面这个**合法**状态抛 `OverflowError`，只去掉 `_finite_work` 时则静默输出 `[0,1,1]`（NaN 变黑），有防护时输出 `[1,1,1]`：
  `input.white=1e-9, input.gamma=0.1, cdl.power=[8,1,1]`，输入 `[[1,1,1]]`（通过 `validate_grade_state`）。
  建议加一条测例：用上述状态调用 `apply_grade_state`，断言不抛异常、输出有限且在 [0,1]，并断言期望值 `[1,1,1]`。这样两层防护被删任一层都会失败。随机探测表明：去掉防护、保留 `gamma>=0.1` 时，4 万次中仍有 1847 次 `OverflowError`，所以防护不是死代码，缺的只是测例。
- **R-6（Minor，不阻断）**：低侧软膝没有测例（单独删除 `_soft_toward_lo`、把低侧膝改成常数 `lo`、起点改成 `lo`、改错指数常数均存活）；高侧也只钉住“存在且有界”，不钉形状（把膝改成线性 `knee + 0.5t` 存活）。AC-04 当前文字为“膝部渐近，不越出 black/white”，范围已钉；低侧对称用例与一个手算金值（例如 `soft=0.2`、`x=0.85` → `1 - 0.2*exp(-0.25) ≈ 0.844249`）建议顺手补上。
- **R-3、R-4（Minor，延续，未复核）**：`schema`/`exposure_ev` 范围/布尔当数字的校验分支覆盖，及测试里 `cases[:-1]` 的遗留写法；本轮新增的 `exposure_ev=9` 测例已覆盖 `exposure_ev` 范围一项（该项关闭），其余两项仍开放。

### 复核结论

**changes_requested**（Blocker：**0**；残留 Major：**1**，即 R-5）。

R-1 的**行为**已修复且经随机探测验证，R-2 的高侧目标已钉住；但 R-1 的防护层没有任何会失败的测例，同一类 false green 在本评审首轮即被列为阻断项（B-1），因此不能给 `reviewed`。补上 R-5 的一条测例并复跑即可转为 `reviewed`；R-6 可同时补，也可留作后续 Minor。

本复核仍是独立审查记录，**不代替 QA，也不代替合并/发布授权**。QA 记录与合并授权仍为 pending；未宣称任何 OBS/GPU/真机验证。

## 修复复核（三）：R-5 / R-6

- 复核版本：`cb178331a32c02c9921ad37f8a4f906240743ef5`（`git rev-parse HEAD` 已确认；单个新提交 `test(s2): pin overflow guard with reproducing extreme state`）。`product/yx_cwb_s2/` 相对 `9652cef` **无改动**，只改了测试与文档；`contracts/` 无改动。未推送，未生成 evidence JSON，未启动 OBS。
- `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v` → **Ran 19, OK**。
- 方法同前：仓库外临时目录从 git 对象导出，变异后以退出码判定，先确认未变异版本通过。

### 逐项结果

| 编号 | 复核结果 | 证据 |
|---|---|---|
| R-5 溢出防护钉住 | **partial（残留 Major R-7）** | `test_extreme_legal_state_does_not_overflow` 改为 `white=1e-9, gamma=0.1, power=[8,1,1]`，期望 `[1,1,1]`（正是上轮给出的复现）。变异结果：`_finite_work` 改成恒等 → **被杀**；两层防护同时删除 → **被杀**；`_WORK_LIMIT` 提到 1e300 → **被杀**。**但** `_pow_safe` 的 `OverflowError` 捕获单独删除 → **仍存活**，而它保护的是另一条可达路径，见 R-7。 |
| R-6 低侧软膝 | **pass** | 新增 `test_softclip_low_knee_differs_from_hard_clamp`（`black=0, soft=0.2`，输入 0.15）。删除 `_soft_toward_lo`、低侧膝改成常数 `lo`、起点改成 `lo`、改错指数常数，现在全部被杀。 |

### 残留问题

- **R-7（Major，R-5 的另一半）**：`_pow_safe` 里的 `except OverflowError` 单独删除后 19 个测试仍全绿，而它挡住的是一条**合法状态可达**的崩溃路径：`input.white=1e-300, input.gamma=0.1`（默认中性其余字段），输入 `[[1,1,1]]`。该状态通过 `validate_grade_state`；有防护时输出 `[1,1,1]`，只删除捕获时抛 `OverflowError`（输入阶段 `x=1e300`，`x**10` 溢出，早于 `_finite_work`）。上轮我写的验收标准是“两层防护被删任一层都会失败”，目前只满足一层。建议：再加一条测例（或在现有测例里加一个子用例）：`white=1e-300, gamma=0.1`，断言不抛异常且输出 `[1,1,1]`。
- **R-8（Minor，不阻断，未复核项的现状）**：软膝形状只钉到“存在、有界、不同于硬夹取”，高侧或低侧改成线性膝仍存活；`_finite_work` 的 NaN 归一分支（改为返回 0.0）也存活。AC-04 文字（范围）已钉，建议后续补一个手算金值，不要求本轮处理。
- **R-3、R-4（Minor，延续）**：`schema` 检查、布尔值当数字的校验分支无测例；`cases[:-1]` 遗留写法。同前，不阻断。

### 复核结论

**changes_requested**（Blocker：**0**；残留 Major：**1**，即 R-7）。

R-6 已关闭；R-5 对 `_finite_work` 层已钉住，但同一类崩溃的另一条路径（输入阶段 `pow` 溢出）仍没有会失败的测例。补上 R-7 的一条测例并复跑后，即可转为 `reviewed`；其余均为 Minor。

本复核仍是独立审查记录，**不代替 QA，也不代替合并/发布授权**。QA 记录与合并授权仍为 pending；未宣称任何 OBS/GPU/真机验证。

## 修复复核（四）：R-7

- 复核版本：`eabb3218486c6a284ec327b92314ea13d7f4b9a4`（`git rev-parse HEAD` 已确认；单个新提交 `test(s2): pin OverflowError catch with tiny white span`）。`product/yx_cwb_s2/` 相对 `cb17833` **无改动**，只加测试；`contracts/` 无改动。未推送，未生成 evidence JSON，未启动 OBS。
- `python -B -m unittest discover -s product/tests -p "test_s2_*.py" -v` → **Ran 19, OK**。
- 方法同前：仓库外临时目录从 git 对象导出，变异后以退出码判定，先确认未变异版本通过（clean rc=0）。

### 逐项结果

| 编号 | 复核结果 | 证据 |
|---|---|---|
| R-7 `OverflowError` 捕获钉住 | **pass** | 在 `test_extreme_legal_state_does_not_overflow` 里新增 `white=1e-300, gamma=0.1` 子用例，期望有限且为 `[1,1,1]`。变异结果：删除 `_pow_safe` 的 `OverflowError` 捕获 → **被杀**（上轮存活）；捕获改为返回 `0.0` → **被杀**；`_finite_work` 恒等 → **被杀**；两层防护同时删除 → **被杀**；`_WORK_LIMIT` 提到 1e300 → **被杀**；软膝整体禁用／单独禁用高侧或低侧 → **全部被杀**。 |
| R-1／R-5 总体 | **pass** | 另做 3.9 万组随机合法状态（含 `white-black` 低至 1e-9、1e-300，各参数取上下界、`unconfirmed`）：**0 个异常，0 个像素越出 `[output.black, output.white]` 或非有限**。 |

### 残留问题

- 无 Blocker，无 Major。
- Minor（不阻断，延续）：
  - R-8：软膝形状只钉到“存在、有界、不同于硬夹取”，高/低侧改为线性膝仍存活；`_finite_work` 的 NaN 归一分支无测例。
  - R-3：`schema` 检查与“布尔值当数字”两个校验分支无测例（`exposure_ev` 范围已覆盖）。
  - R-4：`test_rejects_bad_ranges_and_types` 里 `cases[:-1]` 的遗留写法与注释。
  - 建议后续在同一模块补充，不影响本任务 AC-01…AC-04 的符合性。

### 复核结论

**reviewed**（Blocker：**0**；Major：**0**；Minor：见上，均不阻断）。

AC-01…AC-04 在 tip `eabb3218486c6a284ec327b92314ea13d7f4b9a4` 上均有会失败的测例钉住，首轮 B-1/B-2/B-3 与 M-1/M-2/M-3 及后续 R-1/R-2/R-5/R-6/R-7 已全部关闭。无 Log/HLG 静默推断，`unconfirmed` 旁路有测例，`contracts/` 无改动，范围内无 OBS/GPU/UI/LUT 文件 I/O，具名键为产品自有 `yx_cwb.*`，内容哈希排除 `revision` 且稳定。

本记录是**独立审查（`independent`）**的结论，**不代替 QA，也不代替合并/发布授权**。QA 记录与合并授权仍为 pending；未宣称任何 OBS/GPU/真机验证；也未检查 S1 `set_grade_state` 哈希与本模块哈希的联调（任务卡已声明留待后续 PR）。