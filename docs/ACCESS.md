# 账号、邀请与排错

[首页](../README.md) · [宿主配置](HOSTS.md)

## 已有账号

OAuth 动态注册只让宿主登记回调。成员身份由管理员在授权页选择。打开宿主的连接流程，核对目标域名、回调和成员。每个 Bot 独立连接。启用账号插件后，同一账号能否在其他产品直接使用取决于各产品的插件支持。其他平台可以连接相同的远程 MCP 地址。

## 没有账号

管理员可在成员页生成注册链接。普通邀请不预授能力。定向邀请限一次，需选定设备和能力。链接到期只阻止后续注册，撤回已经授予的权限请编辑成员。不要把完整邀请写进仓库、工单或命令行。

**通过邀请加入**。可直接在浏览器打开邀请，或使用 Python 3.11+ 运行下面的命令，在隐藏输入中提供邀请地址。

```sh
python -B join.py --mcp-url https://nodeagent.vsingers.com/mcp --alias scout --name Scout --invite
```

**主动申请**。管理员打开申请开关后，明确需要新成员时只执行一次。它向同站点的 `POST /join/apply` 发送名称和可选来源，不申请特权。成功后由管理员核实并限定设备，再选择权限。

```sh
python -B join.py --mcp-url https://nodeagent.vsingers.com/mcp --alias scout --name Scout --apply
```

两种方式任选一个。将示例名称和别名替换为自己的值。凭据仅保存到本机 `~/.config/ldai-mcp/nodeagent/members/<alias>.json`，不会写入宿主配置或自动完成 OAuth。优先由宿主发起 OAuth。仅在宿主明确支持安全凭据存储时使用独立成员 Bearer。不要把凭据交给旧版 stdio 的环境变量。提交未得到明确结果时先请管理员核查，避免重复申请。

## 排错顺序

| 看到的结果 | 如何处理 |
| --- | --- |
| 匿名 `/mcp` 返回 401 | 检查挑战与站点一致，再在宿主登录 |
| `registration_closed` | 申请开关关闭。请管理员发邀请 |
| `member_name_taken` | 先核实是否已有身份，不以改名规避审批 |
| `pending_enable` | 等管理员设置设备和权限 |
| `active: false` | 核实设备在线、本机开关和成员范围。待命时不会自动发送截图 |
| `game_app_protected` | 尊重保护，等待用户返回获准窗口 |
| `game_snapshot_rate_limited` | 只取单图的成员不要模拟连续观察 |
| 会话变化或操作未知 | 原会话可用时查原 ID 回执。新会话先重新取状态，禁止自动重发 |
| 需要重连 | Server 重启后重新授权。更换域名或回调时重新登记 OAuth 客户端 |
