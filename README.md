<div align="center">
  <img src="plugin/assets/nodeagent.svg" width="68" height="68" alt="NodeAgent">
  <h1>NodeAgent MCP</h1>
  <p><strong>让你的 Agent 看懂当前回合，也能读到获准的游戏数据。</strong></p>
  <p><a href="AGENTS.md">交给 Agent 安装</a>　·　<a href="docs/HOSTS.md">各宿主设置</a>　·　<a href="plugin/">账号插件</a>　·　<a href="docs/STDIO.md">本机工具</a>　·　<a href="README.en.md">English</a></p>
</div>

## 从一个地址开始

| 远程 MCP | 认证 | 首次检查 |
| --- | --- | --- |
| `https://nodeagent.vsingers.com/mcp` | Streamable HTTP · OAuth · DCR | `game_status({})` |

这是维护者实例。连接需要获准的成员账号。自建服务请换成自己的 HTTPS 地址。设备端在 Windows x64 的 NodeAgent Client 打开「游戏」，之后由成员按需调用。只查状态不会取屏。

> **把这段发给你的 Agent**
>
> 请按 https://github.com/LastDreamTeam/LDAI_NodeAgentMCP 的 AGENTS.md 为当前宿主接入 NodeAgent。复用同地址的账号插件或连接，已有配置只增补所需条目。需要我登录时给出授权入口。最后只查状态，告诉我当前成员能看到哪些设备、具有什么权限。不要截图、操作或新建账号。

### 选择你正在用的宿主

| 宿主 | 最短路径 | 生成对应配置 |
| --- | --- | --- |
| [ChatGPT 网页](docs/HOSTS.md#chatgpt-网页) | 复用账号连接。若只看到「Open in desktop app」，回插件列表点 **+ → Add custom MCP server**，选 OAuth | `python direct.py chatgpt` |
| [Codex](docs/HOSTS.md#codex) | 已有远程插件时直接选用。也可以运行 `codex mcp add nodeagent --url https://nodeagent.vsingers.com/mcp` | `python direct.py codex` |
| [DeepSeek Harness](docs/HOSTS.md) | 将服务器条目合入现有 MCP manager，确认宿主提供账号授权入口 | `python direct.py dsh` |
| [Hermes](docs/HOSTS.md#hermes-agent) | 用当前实例的 MCP 命令或合并到 `mcp_servers` | `python direct.py hermes` |
| [Antigravity](docs/HOSTS.md) | 在 MCP 配置中使用 `serverUrl` | `python direct.py antigravity` |
| [Grok Build / Cursor](docs/HOSTS.md) | 桌面版选择 Cursor JSON，终端版使用 Grok 配置 | `python direct.py cursor` 或 `python direct.py grok` |
| [其他宿主](docs/HOSTS.md#其他宿主) | 支持远程 HTTP 和 OAuth 即可尝试。另有 Claude Code 和 VS Code 模板 | `python direct.py other` |

原生支持远程 MCP 时，填上面的地址就够了。如果需要生成配置，在仓库目录用 Python 3.11+ 运行表中命令。脚本只打印配置，不会自动写入宿主。可加 `--url https://example.org/mcp` 改用自建服务。

## 第一次连接，先验身份

1. 在宿主发起 OAuth，核对站点和回调。由管理员选中这次实际使用的成员。每个 Bot 独立授权，地址可以共用。
2. 刷新工具，调用 `game_status`。确认账号、设备与 `capabilities`。多设备时从 `sessions` 选定一台。若只看到 `nodeagent_desktop_status`，当前为桌面授权。
3. 如果没有账号，请管理员发邀请。普通申请默认没有能力。管理员可以发**单次预授权邀请**，只对指定设备开放勾选的能力。[注册与排错](docs/ACCESS.md)

<details>
<summary>连接失败时先检查哪一层？</summary>

运行 `python direct.py --check` 检查 HTTPS、OAuth 发现和匿名访问挑战。未登录请求应返回 401。通过后还要在宿主完成授权，再用状态工具核对身份。不要把邀请、授权码或访问凭据贴进聊天记录。

</details>

## 在一局游戏中

**Agent　→　NodeAgent Server　→　NodeAgent Client　→　获准窗口或本机工具**

| 你可以这样说 | Agent 调用 | 权限和限制 |
| --- | --- | --- |
| 先看一眼，哪条防线最危险？ | `game_observe` | 传 `snapshot:true`。需要看细节时可以局部取图 |
| 跟到这回合结束，有变化再提醒我 | 带 `since_seq` 和 `wait_ms` 的 `game_observe` | 需要连续跟看和宿主持续运行。画面不变时可只返回状态 |
| 回看刚才几秒 | `game_replay` | 限同一来源的已有缓存，实时通道最多 8 秒。可选关键帧或静音 AVI |
| 查一下 Mod 里的回合数据 | `game_tools` → `game_call` | 仅限本机已登记工具。只读查询可独立于取屏 |
| 按我刚确认的目标操作 | `game_input` → `game_receipt` | 需要控制权限、同一窗口和本机许可 |
| 这局先看到这里 | `game_stop` | 结束当前成员的观察。其他成员可以继续 |

**本机服务不需要开游戏**　在 Client 的设备页登记一次已有 MCP 或本地 API。Bot 先调 `game_tools` 查看工具与参数，再调 `game_call`。按需启动、分页和排错见[本机服务](docs/LOCAL_SERVICES.md)。

**v0.11.0 的声音权限**　系统播放默认关闭，需本机授权完整桌面和声音、成员具备 `audio` 和宿主支持。仅在用户明确要求时以 `source:"display"`、`audio:true` 开始跟看，用 `game_replay` 的 `format:"audio"` 读取短 WAV。禁止自动扩大采集范围。WebRTC 与 WSS 由设备协商，Bot 仍按次取图和音频。

**v0.12.0 的跟看**　本机打开游戏、成员已获跟看权限后，将 `game_status` 返回的 `session_id` 交给 `game_observe` 即可。省略 `source` 跟随本机设置，默认连续观察所有显示器，可在高级选项改成锁窗、单屏或应用限制。切窗后看新画面再操作，结束时调 `game_stop`。只看一张用 `snapshot:true`。`timing_us` 区分服务端与设备耗时。常规升级保留数据目录、控制器凭据与公网地址可延续 OAuth 会话，0.11 的旧内存令牌首次升级需重连。

**低延迟跟看**　复用同一个 `session_id`，不用每帧重查设备。先用 `max_width: 960` 取概览，再把上次响应的 `seq` 传给 `since_seq`，例如等待上限 `wait_ms: 350`。收到 `unchanged: true` 时沿用上次画面并读取最新游标、工具状态和变化。需要强制取图时省略 `since_seq`。Client v0.9.3 起，切换裁剪或宽度会重新取图。速度受宿主、网络、画面大小及本机负载共同影响。

本机暂停、关闭和应用保护优先。新会话要重新观察，结果未明的操作不得自动重发。支持的媒体与持续跟进时长由实际宿主决定。[给 Agent 的完整调用约定](plugin/skills/nodeagent/SKILL.md)

## 仓库导航

- [账号插件源码](plugin/)包含自己的 `plugin.json`、`mcp.json`、图标和技能。打包时只包含该目录内四个文件，运行 `python pack_plugin.py` 即可在 `dist/` 生成 ZIP。个人账号中创建的插件不会随仓库链接自动分享。
- [本机 stdio 连接器](docs/STDIO.md)保留终端任务、聊天、群组、共享资料和多账号路由。仓库根目录的旧清单与 `client_config.py` 供这类部署使用。
- [测试](tests/)可用 `python -B -m unittest discover -s tests -v` 运行。宿主模板的格式验证与真实账号授权分别记录。
- [GNU AGPL-3.0-only](LICENSE) · 第三方工具和服务适用各自条款。
