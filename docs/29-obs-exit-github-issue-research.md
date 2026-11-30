# OBS 退出残留：官方 GitHub Issue / PR 核对

核对日期：2026-11-29。范围：obsproject/obs-studio 与 obsproject/obs-browser 的公开 Issues、PR、评论及合并状态；不运行 OBS、不改代码、不提交 issue。

## 结论

本轮没有找到完全匹配“OBS 33.0.3 前端探针在 UI 线程直接 ExitProcess(77)，父 Python 已获得 77，部分进程枚举仍见零线程对象，并发生插件 DLL 覆盖 WinError 32”的官方报告或已确认修复。这里的“没有找到”仅限所列检索，不代表不存在。不能据下列相似报告把根因归给 obs-browser、CEF 或 yx-grade。

任务提供的本地证据（本调研未复跑）：异常路径是直接 ExitProcess(77) 中断注入；正常关闭回归能卸载。它与 File → Exit 后线程仍运行、阻塞于 join / 网络请求的普通退出卡死不是同一复现条件。零线程枚举对象、父进程拿到退出码、DLL 文件仍不可覆盖是三个需要分别求证的观察；这些 GitHub 报告没有建立三者的因果链。

## 最相关报告与修复

| 官方条目 | 已核实状态 | 实际范围与本案差异 |
|---|---|---|
| [obs-studio #11658](https://github.com/obsproject/obs-studio/issues/11658) Zombie process when using multiple OBS instances with browser sources | closed / completed | Windows 11、OBS 31.0.0，多实例浏览器源失效后，正常关闭仍有后台进程。未报告 ExitProcess、零线程或 DLL 锁。标题的 zombie 是报告者用词，不是 Windows 内核对象诊断。 |
| [obs-browser PR #476](https://github.com/obsproject/obs-browser/pull/476) Don't loop CEF exit while shutting down if task post fails | **merged 2025-03-12**；提交 ac34d8ed63ee3c002a1df36a6b93fc51e8e55ed7 | 真正接受的修复：CEF 初始化失败、manager thread 已退出时，停止向无消息循环的线程无限重试投递退出任务。测试写明 Ubuntu 24.04 / X11 / NVIDIA，以及无效 SingletonCookie。不是直接 ExitProcess 的修复。 |
| [obs-studio PR #11977](https://github.com/obsproject/obs-studio/pull/11977) obs-browser: Update version to 2.24.6 | **merged 2025-03-17**；提交 95cea5487bd163dfea15c72609d33bd51ecc2556 | 正文明确包含 ac34d8e，并写 Fixes #11658；因此 #11658 有实际修复链，不仅仅是“已关闭”。本轮未核对本机 OBS 33.0.3 的 obs-browser 二进制，不能推断现场是否包含或命中了该路径。 |
| [obs-browser #521](https://github.com/obsproject/obs-browser/issues/521) Windows Shutdown deadlock | **closed / not_planned** | 报告者声称 OBS 32.1.2 正常关窗时 manager_thread.join 阻塞 STA 消息泵、CEF COM Release 死锁；正文的堆栈与 4/5、14/14 结果是报告者说法。**维护者没有确认技术归因**；见下文。 |
| [obs-browser PR #522](https://github.com/obsproject/obs-browser/pull/522) win32: pump messages during manager_thread join | **closed，未合并，merged_at=null** | 与 #521 配套。不能作为官方已接受补丁，也不能称“更新 OBS 就已修复的 STA 死锁”。 |
| [obs-studio PR #12668](https://github.com/obsproject/obs-studio/pull/12668) frontend: Adjust application shutdown logic | **merged 2025-12-01**；提交 bd2024eb814ea0380b2e1c4828b4307eacb5b458 | Windows 注销/关机 WM_QUERYENDSESSION / WM_ENDSESSION、提高退出优先级防止 browser 子进程过早终止，以及较早移除异常退出哨兵。属于会话结束与正常退出收尾，不是 UI 线程 ExitProcess 注入。 |

## 维护者评论，避免误读“closed = fixed”

- #521：Fenrirthviti（MEMBER）[关闭评论](https://github.com/obsproject/obs-browser/issues/521#issuecomment-4514416980)说明不接受 AI 生成报告；#522 的[关闭评论](https://github.com/obsproject/obs-browser/pull/522#issuecomment-4514418144)同样针对 AI 生成提交。这是贡献政策处理，既不是技术确认，也不是技术证伪。报告者随后承认自己没有该细节的强背景，见[后续评论](https://github.com/obsproject/obs-browser/issues/521#issuecomment-4514678810)。因此只保留为待独立验证线索。
- #476：RytoEX（MEMBER）[评论](https://github.com/obsproject/obs-browser/pull/476#issuecomment-2691399052)认为解释看起来合理，并希望再有人审查；随后确有 merged_at，与 #522 未合并不同。
- [obs-browser #465](https://github.com/obsproject/obs-browser/issues/465)：多实例共享浏览器配置问题，closed / not_planned。RytoEX [指出配置冲突及 CEF profile 锁](https://github.com/obsproject/obs-browser/issues/465#issuecomment-2484094735)；Fenrirthviti [最后关闭并建议每实例独立 portable 安装](https://github.com/obsproject/obs-browser/issues/465#issuecomment-3109608318)。这里的 profile 锁不是本案插件 DLL 映像锁，不能混为一谈。
- [obs-studio #9955](https://github.com/obsproject/obs-studio/issues/9955)：closed / completed；Fenrirthviti [明确提醒](https://github.com/obsproject/obs-studio/issues/9955#issuecomment-1877765485)，异常退出提示有很多潜在原因，同一提示不说明根因相同；[关闭理由](https://github.com/obsproject/obs-studio/issues/9955#issuecomment-1879105456)是原报告不再发生、很可能配置或第三方插件问题。不是通用退出修复。

## 其他近似项

[obs-studio #12162](https://github.com/obsproject/obs-studio/issues/12162)目前 open：报告 OBS 31.0.3 / Windows 11 在更新请求 TLS 握手停滞时，正常退出要等约五分钟。页面没有维护者确认根因的评论或已合并修复。它需要正在等待网络请求的存活线程，与已获退出码并枚举到零线程的观察不同。

## 检索与证据边界

使用 GitHub REST search/issues（包含 issue 与 PR）及具体 issue/comments、pulls、timeline 核对状态。检索覆盖两仓库的 ExitProcess，以及 shutdown deadlock、exit hang、zombie、zero threads、WinError 32、DLL exit locked；另用网页搜索定位入口。

原始输出摘录：

```text
repo:obsproject/obs-studio ExitProcess -> []
repo:obsproject/obs-browser "ExitProcess" COUNT 0 []
repo:obsproject/obs-browser shutdown deadlock -> #521, #522, #181, #476, #392
#521 state=closed state_reason=not_planned
#522 state=closed merged_at=null
#476 merged=True 2025-03-12T21:16:33Z ac34d8ed63ee3c002a1df36a6b93fc51e8e55ed7
#11977 merged=True 2025-03-17T22:56:47Z 95cea5487bd163dfea15c72609d33bd51ecc2556
#12668 merged=True 2025-12-01T21:40:34Z bd2024eb814ea0380b2e1c4828b4307eacb5b458
```

GitHub 搜索可能把短语拆词：zero threads / WinError 32 搜索返回了明显不相关项，不能把返回数量当作精确匹配数量。未核对 33.0.3 二进制、未做 Windows 内核/句柄归属检查、未复跑注入实验，因此没有声称已找到本案根因，也没有建议据此修改插件卸载逻辑。

可粘贴只读验收命令（不启动 OBS）：

```powershell
Get-Item 'D:/Users/Administrator/Documents/yx-color-workbench/docs/29-obs-exit-github-issue-research.md' | Select-Object FullName,Length
Invoke-RestMethod 'https://api.github.com/repos/obsproject/obs-browser/pulls/522' | Select-Object state,merged,merged_at
Invoke-RestMethod 'https://api.github.com/repos/obsproject/obs-browser/pulls/476' | Select-Object state,merged,merged_at
```

## ExitProcess 注入方式的独立风险

根 agent 同轮核对的 [Microsoft ExitProcess 文档](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitprocess)说明：ExitProcess 先终止其他线程，再向 DLL 发送 DLL_PROCESS_DETACH；如果已终止线程持有的锁在 DLL detach 中再次需要，可能死锁。这为中断注入与正常关闭行为不同提供了平台层面的可能机制，但本机没有 detach 堆栈或锁归属证据，**未证实是本案根因**。尤其不能仅凭零线程对象或 WinError 32 就断定某个 DLL 的 detach 死锁。
