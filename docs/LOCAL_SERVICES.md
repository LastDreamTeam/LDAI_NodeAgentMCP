# 本机服务 · Local services

在 Client 设备页启用本机服务。选择已有连接或手工登记一项，保存后可点探测。只有登记过的服务才会出现在授权 Bot 的目录里。Server 成员需具备工具权限，Unity 同时遵循设备页 Unity 开关。无需打开游戏、远控或屏幕观察。

| 服务 | 第一次怎么设 | 运行时 |
| --- | --- | --- |
| Streamable HTTP | 选本机配置中的 MCP 地址，或填完整回环 URL | Client 按需初始化会话，读取所有上游目录页。可选本机启动器只用于尚未启动的服务 |
| SSE | 选择原服务的 SSE 地址 | 用于已有的旧版 MCP 服务 |
| stdio | 选择本机可执行文件绝对路径，参数按 JSON 数组填写 | Client 直接启动进程，服务被移除或设备连接结束后回收 |
| HTTP API | 填完整回环接口、GET 或 POST 和参数结构 | GET 使用查询参数，POST 使用 JSON 正文。列出接口不代表已调用成功 |

候选只供设备所有者选择。已选择的 HTTP 项按本机配置名解析，未登记的其他项目不会共享。换机后确认该设备上对应的配置和可执行文件即可，无需重新填写每项工具。服务的工具、参数及版本由服务本身提供。Unity 需要编辑器里的 MCP 插件已关联目标项目。HTTP 服务运行不代表已连接编辑器。

## 从发现到回执

以下是每个 MCP 工具的参数，示例中的 `unity` 是设备上登记的服务名。仅当目录实际返回 `manage_scene` 且支持 `get_active` 时，才使用这条查询。多台设备时提供同一个 `node_id`。

1. 调用 `game_tools`。先看 `services` 的状态，再看 `tools` 中的 `name`、`description` 与 `inputSchema`。如果返回 `next_cursor`，把它作为下一页 `cursor`，后续页省略 `refresh`。

```json
{"service":"unity","refresh":true}
```

2. 调用 `game_call`。每个新操作用一个新编号。读取实际的文本、结构数据、图片和错误。只读授权限于服务明确标记的只读方法或 GET。没有标记的方法需要控制权限。

```json
{"service":"unity","tool":"manage_scene","arguments":{"action":"get_active"},"id":"scene-query-0001"}
```

3. 中途断线时，使用 `game_receipt` 查询同一设备、账号、服务和原编号。结果不明时不要用新编号重试写操作。

```json
{"service":"unity","id":"scene-query-0001"}
```

Client 重启后保留去重记录，完整结果只在有界内存里短暂保存。看到 `result_available:false` 或 `outcome_unknown` 就不能由回执推断实际执行结果。旧版游戏固定别名仍可通过 `game_tools` 的 `aliases:true` 和 `session_id` 查询。

| 看到的状态 | 检查项 |
| --- | --- |
| `not_registered` | 本机是否已登记对应服务 |
| `disabled` | 设备上是否启用了服务及对应开关 |
| `not_running` | 服务进程、回环端口或启动器路径 |
| `bridge_forbidden` / `bridge_read_only` | 成员是否有工具或所需控制权限 |
| `unavailable` / `timeout` | MCP 握手、进程状态、编辑器连接与回执 |
| 工具返回错误 | 读上游的实际错误和参数结构。不要把调用回执当作业务成功 |

若宿主还只看到旧的 `game_call(session_id, tool, id)`，刷新工具目录。无需在 Bot 一端安装 Unity、Blender 或本机 MCP。
