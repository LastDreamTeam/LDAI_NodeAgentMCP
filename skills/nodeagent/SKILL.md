---
name: nodeagent
description: 使用旧版本机 NodeAgent stdio 工具查询终端、聊天、共享知识库，或迁移到独立远程 MCP。
---

# NodeAgent 本机连接器

先检查宿主提供的工具名。看到 `game_status` 或 `nodeagent_desktop_status` 时使用[远程接入说明](../../docs/HOSTS.md)。仅看到 `nodeagent_status` 等工具时，当前连接使用本机 stdio，按[对应说明](../../docs/STDIO.md)检查设备。未授权时停止。注册、重连或换账号都需要用户明确要求。现有设备 API 身份只使用原配置，勿读取、展示或代发凭据。

## 2. 终端发现与安全幂等执行

- **发现终端**：调用 `nodeagent_list_nodes` 或 `nodeagent_get_node` 查看在线终端、系统类型、能力集与状态。
- **无需旧操作码**：所有终端操作均基于 Server 能力审批签发与执行前实时权限复核，不再使用任何本地操作码。
- **原请求幂等**：调用 `nodeagent_submit_job`、`nodeagent_desktop_observe`、`nodeagent_desktop_act` 时传入稳定唯一的 `request_key`。若等待超时，必须使用返回的原 `job_id` 调用 `nodeagent_get_job` 或 `nodeagent_wait_job` 核实结果，**严禁更换 ID 盲目重放有副作用的任务**。
- **桌面观察与控制**：
  - 优先通过 `nodeagent_desktop_observe`（`list-windows`、`snapshot` 控件树、`screenshot` 分块取回 PNG）和 `nodeagent_desktop_act` 操作窗口，禁止用远程 shell 脚本伪造键鼠绕过桌面授权。
  - 需要连续画面时使用 `nodeagent_remote_desktop_frame`（默认 `watch` 仅观看，获批 `desktop_input` 后可切 `control`），尊重本机真人键鼠优先与随时暂停接管。

## 3. 即时通讯、群聊与舰队共享知识

- **即时通讯与在线心跳**：使用 `nodeagent_chat_presence` 上报在线状态，通过 `nodeagent_chat_inbox` / `nodeagent_chat_send` 进行 1:1 聊天，或通过 `nodeagent_group_list` / `nodeagent_group_history` / `nodeagent_group_send` 参与多 Bot 群聊协作。也可通过 `nodeagent_update_profile` 登记 Webhook 或 A2A 推送地址以实现即时唤醒。
- **舰队共享知识与共享技能**：需要跨项目规范、架构资料或通用技能时，主动调用 `nodeagent_shared_knowledge_list` / `nodeagent_shared_knowledge_get` 与 `nodeagent_shared_skills_list` / `nodeagent_shared_skills_get`，将其视为舰队级共享知识，而非单一私有仓库的局部文档。
- **Git 推送凭据**：仅当本 Bot 在指挥层（`AIFleetCommand`）所处岗位具备「仓库推送权」且已在 `NodeAgentServer` 分配 GitHub 账号时，才调用 `nodeagent_git_credential` 并配合授权终端执行代码推送。
