# NodeAgent MCP

[中文](README.md) · [Install with an agent](AGENTS.md) · [Host setup](docs/HOSTS.md) · [Account plugin](plugin/)

Connect an authorized assistant to a Windows game window or a registered local tool. The client keeps a local switch, app protection and a manual veto. The server checks the member and device for each request.

**ChatGPT web** · If the plugin says “desktop only” or “Open in desktop app”, look for an existing remote connection first. To add one, open [Plugins](https://chatgpt.com/plugins) → **+ → Add custom MCP server**. Use `NodeAgent Direct` as the name, check the OAuth endpoints and choose **Create as a plugin**. The owner completes consent on the NodeAgent site.

1. Use the maintained endpoint `https://nodeagent.vsingers.com/mcp` or your own HTTPS endpoint ending in `/mcp`. Choose Streamable HTTP, OAuth, dynamic client registration and scope `mcp`. Use an existing account plugin where available.
2. For a config snippet run `python direct.py codex` with Python 3.11+. Other targets are `chatgpt`, `dsh`, `hermes`, `antigravity`, `cursor`, `grok`, `claude`, `vscode` and `other`. This command prints configuration only. The optional `--check` validates public discovery, not authorization.
3. Let the owner select the intended member on the authorization page. Use a separate connection for each identity. New applicants need approval. A single-use invitation can preselect a device and specific game capabilities.
4. Refresh the tool list and call `game_status` before taking any pictures. Select one device if needed. Reuse its session ID. For follow-up images pass the previous sequence and a bounded wait. Replay uses a limited in-memory buffer. Check original receipts after an uncertain operation.

For low-latency follow-up, keep the same session and view and pass the latest `seq` as `since_seq`. Start with a 960-pixel overview and a 350 ms wait limit. On `unchanged: true`, keep the previous view and read the new cursor and any authorized tool changes. Omit `since_seq` to request pixels unconditionally. Discard the last view on session or target change.

The [legacy Python stdio connector](docs/STDIO.md) remains available for native fleet APIs and local profiles. [AGPL-3.0-only](LICENSE).

### Source selection in v0.10.0

**Local services without a screen session** • Register the local endpoint once on the device. Use `game_tools` for the actual schema and `game_call` with a service ID, tool name, arguments and stable operation ID. See [local service examples](docs/LOCAL_SERVICES.md).

In v0.11.0, system playback requires explicit whole-desktop and audio consent on the device plus a separate `audio` permission. Only when the user asks for that scope, start a new subscription with `source:"display"` and `audio:true`, then request `game_replay` with `format:"audio"` for a short WAV. No microphone access. The host still pulls media on demand.

For a still, pass `snapshot:true`. On v0.12.0, enable Game locally and grant the member live access. For live follow, pass `session_id` and omit `source` to respect the device default. It covers all displays unless the player limits the scope. Normal focus changes keep the desktop live. Check a fresh view before input. `timing_us` separates device and server work. The first upgrade from v0.11 requires reconnecting once. Subsequent restarts retain valid OAuth sessions with the same data directory, controller credential and public origin. Use `game_stop` when done. The Server retains up to eight seconds of live history in memory. The host still pulls the latest frame on demand. Refresh tool discovery for new optional fields. Input acceptance alone does not confirm application effects.
