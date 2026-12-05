# P2-CASE-A6400-PPOFF-OBS30-01 α6400 PP Off 隔离 OBS 30 输入探针

状态：review（作者实现与隔离 OBS 30 真机运行完成；独立 review / QA pending）

- 用户/问题与可观察目标：用户声明 HDMI 上游为 Sony α6400、Picture Profile Off，并明确授权启动仓库私有 portable OBS 30；在不改客户 OBS 的前提下，确认 Magewell 源能在 OBS 30 加载，并记录 OBS source settings、画布/输出与日志边界。
- 范围与非目标：范围为 `review/runtime-private` 的 OBS 30.0.0、独立场景集合、一个 `dshow_input` Magewell 源、启动/读取/正常关闭和脱敏摘要。非目标为操作相机菜单、识别画面内容、录制/推流、改 grade、证明 PP Off 的 transfer/primaries、关闭 P2 Gate、`isolation_pass`、F05 或客户安装。
- 产品Gate/授权依据：用户 2026-12-05 声明“相机暂时用 6400”“PP Off”并授权隔离 OBS；README 的 P2 真机优先级。相机型号/PP 仅是用户声明，不是 HDMI 自动识别。
- 风险G0/G1/G2及理由：G2；真实采集设备 + OBS runtime。只使用私有 portable host，运行前拒绝任何 `obs64` 进程；用独立 collection；不 force-kill，无法正常关闭则 blocked。
- BA/交互/接口设计与异常、状态owner：脚本生成私有 scene collection，启动隐藏的 portable OBS，等待日志和源装载，读取保存后的 source settings，然后请求正常关闭；原始 log/scene 保留在 Git 忽略目录。设备忙、源装载错误、OBS 提前退出、正常关闭失败均 fail-closed。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/` 或产品 runtime；公开摘要不含完整设备 ID、序列号、帧或用户画面。删除新增 collection/任务文件即可回退。
- AC-01：运行前零 `obs64`；实际 host 版本为 30.0.0；使用 `--portable --multi` 与专用 collection；结束后零 `obs64`，且为正常关闭。
- AC-02：专用 collection 中仅有一个 Magewell `dshow_input`，目标设置 `3840x2160`、`60000/1001`、NV12；OBS 日志没有该源的 load/open error。
- AC-03：脱敏摘要记录用户声明 `camera_model=Sony α6400`、`picture_profile=Off`，同时固定 `declaration_only=true`、`hdmi_infoframe_confirmed=false`、`color_interpretation_confirmed=false`。
- AC-04：摘要固定 `recording_started=false`、`streaming_started=false`、`grade_write=false`、`customer_obs_touched=false`、`p2_gate=false`、`isolation_pass=false`；离线 verifier 与单测通过。
- 依赖与待拍板项：相机固件/HDMI 菜单仍未知；OBS 源属性若不能证明实际协商，只记录“requested/saved”，不得升级为 negotiated。
- 分支/Issue/PR：`codex/p2-case-a6400-ppoff-obs30-01`（堆叠依赖本地 `63e4182`）；Issue/PR pending。
- 作者测试与原始输出：`author` 首轮因把 NV12 FourCC 误作 OBS enum，日志保留 `Video format match failed`，未生成通过摘要；修正为 OBS 30 libdshowcapture `VideoFormat::NV12=201` 后，`author2` 通过；增强日志实际协商解析后 `python -B tools/run_p2_case_a6400_ppoff_obs30_probe.py --run author3` → OBS 30.0.0、`dshow_input`、协商 `3840x2160` / 59.94 / NV12 / buffering disabled、源错误 0、非强制正常退出。`python -B tools/verify_p2_case_a6400_ppoff_obs30_evidence.py` → pass，摘要 SHA-256 `f3beb23bf66ef7b73437092244712b8071d54dcf027c507444d0bb4d0e656a0d`；`python -B -m unittest discover -s product/tests -p test_*.py` → 325 OK；portable → pass；windows → 149 OK / pass。
- 独立review记录/版本/结论：pending。
- QA记录/版本/结论：pending。
- 合并/发布授权：pending；不构成 P2 Gate、发布、客户安装或正式 α6400 支持。
- 未验证项与交接：相机固件/HDMI 输出菜单、InfoFrame、transfer/primaries/matrix、10-bit、HLG/Log、连续帧稳定性、真实 grade/preview/backup 路径。
