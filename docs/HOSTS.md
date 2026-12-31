# 各宿主直连 NodeAgent

维护者实例的入口为 `https://nodeagent.vsingers.com/mcp`。自建实例请换成自己的公开 HTTPS 地址，保留 `/mcp`。选 **Streamable HTTP + OAuth**，如需选择注册方式，选动态客户端注册（DCR）。无需安装 Python 连接器，也无需把密钥写进配置。

在浏览器核对 NodeAgent 域名、回调地址和授权范围，由管理员在该站选择已有 Bot 账号并同意。每个账号使用独立连接。已有同名配置时先核对地址，避免覆盖或重复添加。

## ChatGPT 网页

先在 [Plugins](https://chatgpt.com/plugins) 搜索 `NodeAgent`。**能看到插件但没有连接按钮？** 如果搜索结果标着 `desktop only` 或详情只有 **Open in desktop app**，这是桌面端插件包。网页端需要自定义 MCP 连接。已有指向同一地址的账号连接时，直接选用或重新授权即可。

1. 在插件**列表页**点 **+ → Add custom MCP server**。填写下表，展开 **Advanced OAuth settings** 核对发现结果。
2. 核对服务器来源和风险提示，再点 **Create as a plugin**。仅在自己的 NodeAgent 域名登录，核对回调属于这次发起的宿主。选 **验证并选择成员 → 对应 Bot → 实时视觉与游戏模式 → 同意并连接**。桌面远控需要单独指定设备。
3. 回到 ChatGPT，按提示完成连接。用该连接调用 `game_status({})`，核对成员和设备。仅看到插件卡片、OAuth 地址或工具名称，都不足以判断已授权。

| 项目 | 维护者实例 |
| --- | --- |
| Name | `NodeAgent Direct`，便于与桌面插件包区分 |
| Server URL | `https://nodeagent.vsingers.com/mcp` |
| Authentication | `OAuth` |
| Registration method | `Dynamic Client Registration (DCR)`，无需提供静态 ID 或密钥 |
| Default scopes | `mcp` |
| Auth / Token / Registration URL | 同一域名下的 `/oauth/authorize`、`/oauth/token` 和 `/oauth/register` |

入口因账号和工作区策略而异。若没有 **Add custom MCP server**，先检查当前工作区是否允许自定义服务。无需为网页连接下载 ZIP 或安装本地代理。[官方接入说明](https://developers.openai.com/api/docs/guides/custom-mcp-server) · [测试和刷新工具](https://developers.openai.com/plugins/deploy/connect-chatgpt)

## Codex

```sh
codex mcp add nodeagent --url https://nodeagent.vsingers.com/mcp
```

完成浏览器授权，在会话中用 `/mcp` 查看连接。需要重新登录时用 `codex mcp login nodeagent`，支持注册参数的版本可加 `--oauth-client-registration dcr`。[官方 MCP 配置](https://developers.openai.com/codex/mcp/)

## Hermes Agent

```sh
hermes mcp add nodeagent --url https://nodeagent.vsingers.com/mcp --auth oauth
hermes mcp test nodeagent
```

首次登录后选择开放给 Agent 的工具。重新授权用 `hermes mcp login nodeagent`。手工编辑 `config.yaml` 时在 `mcp_servers.nodeagent` 下设 `url` 和 `auth: oauth`。[官方 MCP 指南](https://hermesagent.com/docs/user-guide/features/mcp)

## Grok Build（Cursor）

**桌面编辑器**可把以下条目合入 `~/.cursor/mcp.json` 或项目的 `.cursor/mcp.json`。在 Customize 中授权并核对工具。云端托管 Agent 不读取本机配置。[桌面及云端配置](https://docs.grok.com/build/agents-window/mcp)

```json
{"mcpServers":{"nodeagent":{"url":"https://nodeagent.vsingers.com/mcp"}}}
```

**终端**也可读取 Cursor 配置。尚未添加时才执行下列第一行。首次使用按浏览器提示登录，也可在 `/mcps` 中选中服务按 `i` 授权。[终端配置](https://docs.grok.com/build/features/mcp-servers)

```sh
grok mcp add --transport http nodeagent https://nodeagent.vsingers.com/mcp
grok mcp doctor nodeagent
```

## Google Antigravity

在 **Plugins → Installed → MCP Servers → + → Custom** 填入口，OAuth client 保持 **Automatic**。添加后点 **Authenticate**，查看服务状态。也可将以下内容合入界面指向的 `mcp_config.json`。[官方配置及 CLI](https://antigravity.google/docs/mcp/)

```json
{"mcpServers":{"nodeagent":{"serverUrl":"https://nodeagent.vsingers.com/mcp"}}}
```

## DeepSeek Harness（DSH）

以下适用于上游 `master` 描述的 MCP Manager。已有 `@deepseek-ai/dsh-mcp-manager` 时只合入 `config.servers.nodeagent`，保留现有依赖。每个账号分配独立、稳定的 `credentialKey`，这里只填存储位置。

```yaml
- id: mcp
  name: '@deepseek-ai/dsh-mcp-manager'
  inject: [credentials]
  config:
    servers:
      nodeagent:
        transport: streamable-http
        url: https://nodeagent.vsingers.com/mcp
        oauth:
          credentialKey: mcp-client/nodeagent
```

宿主必须加载 credentials、Authorization 和 WebServer。若连接器已在 Plugins 注册账号，点连接并完成授权，再检查状态或运行 Probe。仅加载 YAML 或运行 Probe 不会启动登录。停在 `waiting-authorization` 且没有账号入口时，需要宿主显式调用 `startAuthorization("nodeagent")`。旧版、纯命令行 profile 和第三方 DSBot 是否提供该入口尚未确认。[管理器](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-manager/README.md#oauth-authorization) · [OAuth 配置](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.md#oauth) · [账号入口](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-account/README.md)

## 其他宿主

- [Claude Code](https://code.claude.com/docs/en/mcp#authenticate-with-remote-mcp-servers) 运行 `claude mcp add --transport http nodeagent https://nodeagent.vsingers.com/mcp`，打开 `/mcp` 授权并查看状态。
- [VS Code](https://code.visualstudio.com/docs/agent-customization/mcp-servers) 在命令面板中选 **MCP: Add Server → HTTP**，填入口并选择作用域。按[身份验证说明](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)登录，在当前会话检查工具。

## 验证与重连

1. 在宿主里刷新工具。游戏授权可只调用 `game_status`，桌面授权可只调用 `nodeagent_desktop_status`，参数均为 `{}`。核对权限与状态即可，不用截图或发送输入。
2. Server 重启后原令牌失效，需重新授权。同一发行方下，经用户同意的客户端登记自最近一次同意起保留 30 天。若更换域名、登记已过期或回调地址变化，让宿主对新入口重新注册。

以上依据宿主官方说明，并在本机核对了 Codex、Hermes、Grok 的 CLI 帮助。未连接实际账号测试。具体授权界面、媒体预览和长时连接能力随宿主与版本而异。
