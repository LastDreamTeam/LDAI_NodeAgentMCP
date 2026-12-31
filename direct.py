# SPDX-License-Identifier: AGPL-3.0-only
"""Print NodeAgent host configuration, optionally checking unauthenticated HTTPS discovery."""
from __future__ import annotations

import argparse
import http.client
import ipaddress
import json
import re
import ssl
import sys
from urllib.parse import urlsplit
from urllib.request import parse_http_list

DEFAULT_URL = "https://nodeagent.vsingers.com/mcp"
HOSTS = ("chatgpt", "codex", "hermes", "antigravity", "dsh", "grok", "cursor", "other", "claude", "vscode")
RESOURCE = "/.well-known/oauth-protected-resource/mcp"
ISSUER = "/.well-known/oauth-authorization-server"
MAX_DOCUMENT = 65536
VERIFIED = "OAuth 发现、动态注册声明、PKCE S256 和匿名 401 挑战均通过。尚未登录或调用工具。"


class DirectError(Exception):
    """OpenAI: Only fixed diagnostic text and numeric HTTP statuses should reach the terminal."""


class SafeParser(argparse.ArgumentParser):
    """OpenAI: Avoid echoing values mistakenly supplied in place of a host name or public URL."""

    def error(self, message: str) -> None:
        """OpenAI: Hide rejected arguments, even for unknown options and missing option values."""
        super().error("请指定受支持的宿主或 --check。仅接受公开的 HTTPS /mcp 入口，请运行 direct.py --help。")


def endpoint(raw: str) -> str:
    """OpenAI: Validate the same bare HTTPS endpoint for every output format and every GET."""
    try:
        if not raw.isascii() or len(raw) > 512 or re.search(r"[\x00-\x20\x7f\\?#%@]", raw):
            raise ValueError
        parsed = urlsplit(raw)
        host, port = parsed.hostname, parsed.port
        if parsed.scheme != "https" or not host or parsed.path != "/mcp" or port in (0, 8888):
            raise ValueError
        if ":" in host:
            ipaddress.IPv6Address(host)
            authority = f"[{host}]"
        else:
            label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
            if len(host) > 253 or not all(re.fullmatch(label, part) for part in host.split(".")):
                raise ValueError
            if re.fullmatch(r"[0-9.]+", host):
                ipaddress.IPv4Address(host)
            authority = host
        if port is not None:
            authority += f":{port}"
        # OpenAI: Rebuild the authority to reject trailing text after an IPv6 literal or a malformed port.
        if authority != parsed.netloc.lower():
            raise ValueError
        return "https://" + authority + "/mcp"
    except ValueError:
        raise DirectError("请使用 https://主机[:端口]/mcp，不能含凭据、查询参数、片段或管理端口 8888。") from None


def render(host: str, url: str) -> str:
    """OpenAI: Emit mergeable fragments. Interactive hosts receive instructions instead of fake config files."""
    if host in ("codex", "grok"):
        return f'[mcp_servers.nodeagent]\nurl = "{url}"'
    if host == "hermes":
        return f'mcp_servers:\n  nodeagent:\n    url: "{url}"\n    auth: oauth'
    if host == "dsh":
        return f"""- id: mcp
  name: '@deepseek-ai/dsh-mcp-manager'
  inject: [credentials]
  config:
    servers:
      nodeagent:
        transport: streamable-http
        url: "{url}"
        oauth:
          credentialKey: mcp-client/nodeagent"""
    if host in ("chatgpt", "other"):
        if host == "chatgpt":
            where = ("先复用同址的账号连接。若只有 Open in desktop app，请返回插件列表。\n"
                     "ChatGPT 网页 Plugins → + → Add custom MCP server")
            name = "NodeAgent Direct"
        else:
            where, name = "宿主的远程 MCP 设置", "nodeagent"
        return (f"{where}\n名称 {name}\n地址 {url}\n"
                "选择 Streamable HTTP 和 OAuth 动态注册（DCR），静态客户端 ID 和密钥留空。\n"
                "在浏览器核对授权范围后连接，刷新工具列表。")
    entry = {"serverUrl" if host == "antigravity" else "url": url}
    if host in ("claude", "vscode"):
        entry["type"] = "http"
    return json.dumps({"mcpServers": {"nodeagent": entry}}, indent=2)


def read_public(url: str, path: str, context: ssl.SSLContext) -> dict:
    """OpenAI: GET one fixed path with TLS verification, no ambient credentials, cookies or redirect handling."""
    target = urlsplit(url)
    conn = http.client.HTTPSConnection(target.hostname, target.port or 443, timeout=8, context=context)
    try:
        conn.request("GET", path, headers={"Host": target.netloc, "Accept": "application/json"})
        reply = conn.getresponse()
        if 300 <= reply.status < 400:
            raise DirectError(f"{path} 返回重定向。请填写最终地址，已停止检查。")
        if path == "/mcp":
            if reply.status != 401:
                raise DirectError(f"/mcp 匿名请求应返回 HTTP 401，实际为 HTTP {reply.status}。")
            scheme, _, params = reply.getheader("WWW-Authenticate", "").partition(" ")
            values = parse_http_list(params)
            expected = {f'resource_metadata="{url.removesuffix("/mcp")}{RESOURCE}"', 'scope="mcp"'}
            if scheme.lower() != "bearer" or len(values) != 2 or set(values) != expected:
                raise DirectError("/mcp 的 Bearer 挑战未声明同源的资源发现地址和 mcp 范围。")
            return {}
        if reply.status != 200:
            raise DirectError(f"{path} 应返回 HTTP 200，实际为 HTTP {reply.status}。")
        if reply.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise DirectError(f"{path} 未返回 application/json。")
        data = reply.read(MAX_DOCUMENT + 1)
        if len(data) > MAX_DOCUMENT:
            raise DirectError(f"{path} 的发现文档超过 64 KiB。")
        result = json.loads(data.decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError
        return result
    except ssl.SSLError:
        raise DirectError(f"{path} 的 TLS 验证或握手失败，请核对域名和证书。") from None
    except (OSError, http.client.HTTPException):
        raise DirectError(f"{path} 无法连接或响应不完整，请核对网络、端口和服务状态。") from None
    except (ValueError, RecursionError):
        raise DirectError(f"{path} 不是有效的 UTF-8 JSON 对象。") from None
    finally:
        conn.close()


def check(url: str) -> None:
    """OpenAI: Match the NodeAgent issuer and DCR contract without following any server-supplied links."""
    origin = url.removesuffix("/mcp")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_default_certs()
    read_public(url, "/mcp", context)
    resource = read_public(url, RESOURCE, context)
    if (resource.get("resource") != url or resource.get("authorization_servers") != [origin]
            or resource.get("scopes_supported") != ["mcp"] or resource.get("bearer_methods_supported") != ["header"]):
        raise DirectError("OAuth 资源、发行方或授权范围与此 NodeAgent 入口不一致。")
    issuer = read_public(url, ISSUER, context)
    expected = {
        "issuer": origin, "registration_endpoint": origin + "/oauth/register",
        "authorization_endpoint": origin + "/oauth/authorize", "token_endpoint": origin + "/oauth/token",
    }
    if any(issuer.get(k) != v for k, v in expected.items()):
        raise DirectError("发行方或 OAuth 注册、授权、令牌地址与此 NodeAgent 入口不一致。")
    required = {
        "code_challenge_methods_supported": "S256", "grant_types_supported": "authorization_code",
        "response_types_supported": "code", "scopes_supported": "mcp", "token_endpoint_auth_methods_supported": "none",
    }
    for key, value in required.items():
        if not isinstance(issuer.get(key), list) or value not in issuer[key]:
            raise DirectError(f"OAuth 发现缺少 {key} 所需的 {value}。")


def main(argv: list[str] | None = None) -> int:
    """OpenAI: Never mix diagnostics into configuration output or write configuration to a file."""
    parser = SafeParser(prog="direct.py", allow_abbrev=False, description="生成 NodeAgent 直连配置，不修改宿主或注册账号。",
                        epilog="将输出合入已有配置。授权后按权限用 game_status 或 nodeagent_desktop_status 验收。详见 docs/HOSTS.md。")
    parser.add_argument("host", choices=HOSTS, nargs="?", help="目标宿主。只检查入口时可省略")
    parser.add_argument("--url", default=DEFAULT_URL, help=f"HTTPS 入口，默认 {DEFAULT_URL}")
    parser.add_argument("--check", action="store_true", help="仅 GET 公开 OAuth 发现和匿名 /mcp，拒绝重定向")
    args = parser.parse_args(argv)
    if not args.host and not args.check:
        parser.error("missing host")
    try:
        url = endpoint(args.url)
    except DirectError as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.check:
        try:
            check(url)
        except DirectError as exc:
            print(exc, file=sys.stderr)
            return 1
        except OSError:
            # OpenAI: Trust-store initialization may fail before a request exists. Avoid exposing local paths.
            print("无法初始化 HTTPS 检查，请检查本机证书和网络设置。", file=sys.stderr)
            return 1
        print(VERIFIED, file=sys.stderr if args.host else sys.stdout)
    if args.host:
        print(render(args.host, url))
    return 0


if __name__ == "__main__":
    # OpenAI: Keep redirected instructions readable on older Windows code pages as well as UTF-8 terminals.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty():
            stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
