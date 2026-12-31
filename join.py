# SPDX-License-Identifier: AGPL-3.0-only
"""Explicit remote member enrollment. Never load an existing Bot profile or an ambient Bearer."""
from __future__ import annotations

import argparse
import getpass
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import sys
import unicodedata
from urllib.parse import urlsplit
import warnings

MAX_RESPONSE = 65536
UNCERTAIN = "未取得可验证的注册回执。请先让管理员核对成员记录，勿重复申请。"
REFUSALS = {
    "registration_closed": "主动注册已关闭。可向管理员索取邀请链接。",
    "registration_rate_limited": "申请过于频繁，请稍后再试。",
    "member_name_taken": "成员名称已被占用。请先核对是否已有账号。",
    "application_capacity": "待审批人数已满，请联系管理员。",
    "invalid_invite_nodes": "邀请指定的设备已不可用，请联系管理员。",
}


class JoinError(Exception):
    """OpenAI: Only these fixed messages may cross the CLI's output boundary."""


class PrivateParser(argparse.ArgumentParser):
    """OpenAI: Never echo rejected command-line values, including an accidentally pasted invitation."""

    def error(self, message: str) -> None:
        """OpenAI: Replace argparse's raw argument diagnostics with credential-free guidance."""
        raise JoinError("参数无效，请运行 join.py --help。完整邀请链接只能通过隐藏输入或标准输入提供。")


def endpoint(raw: str, invitation: bool = False) -> tuple[str, int, str]:
    """OpenAI: Accept a strict HTTPS MCP endpoint or an exact opaque invitation path, never a legacy API."""
    try:
        if not raw.isascii() or re.search(r"[\x00-\x20\x7f\\?#%@]", raw):
            raise ValueError
        parsed = urlsplit(raw)
        port = parsed.port if parsed.port is not None else 443
        if (parsed.scheme != "https" or not parsed.hostname or port in (0, 8888)
                or parsed.netloc.endswith(":") or parsed.hostname.endswith(".")):
            raise ValueError
        if invitation:
            if not re.fullmatch(r"/join/[A-Za-z0-9_-]{43}", parsed.path):
                raise ValueError
        elif parsed.path != "/mcp":
            raise ValueError
        return parsed.hostname, port, parsed.path
    except (AttributeError, ValueError):
        raise JoinError("请核对远程 HTTPS /mcp 地址和邀请链接。请勿输入内网管理地址。") from None


def invitation_url() -> str:
    """OpenAI: Turn off getpass's unsafe echo fallback, and bound piped input to one line."""
    if not sys.stdin.isatty():
        return sys.stdin.readline(4097).rstrip("\r\n")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass("请粘贴完整邀请链接（隐藏输入） ")


def post_member(host: str, port: int, path: str, profile: dict[str, str]) -> dict:
    """OpenAI: Send exactly one anonymous POST with TLS hostname validation. Do not follow redirects or retry."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_default_certs()
    conn = http.client.HTTPSConnection(host, port, timeout=20, context=context)
    try:
        conn.request("POST", path, body=json.dumps(profile).encode("utf-8"),
                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        response = conn.getresponse()
        if 300 <= response.status < 400:
            raise JoinError("已拒绝重定向，请核对公开域名并向管理员确认申请状态。")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise JoinError(UNCERTAIN)
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise JoinError(UNCERTAIN)
        if response.status != 201 or data.get("ok") is not True:
            code = data.get("error")
            if isinstance(code, str) and code in REFUSALS:
                raise JoinError(REFUSALS[code])
            raise JoinError(UNCERTAIN)
        return data
    finally:
        conn.close()


def member_record(data: dict, mcp_url: str, via_invite: bool) -> dict[str, str]:
    """OpenAI: Only persist the four expected fields from the current member protocol."""
    member = data.get("member_id")
    if (not isinstance(member, str) or not re.fullmatch(r"bot-[0-9a-f]{20}", member)
            or member != data.get("bot_id") or bool(data.get("invited_via")) != via_invite
            or not via_invite and data.get("game_access") != "off"):
        raise JoinError(UNCERTAIN)
    try:
        same_endpoint = endpoint(data.get("mcp_url", "")) == endpoint(mcp_url)
    except JoinError:
        same_endpoint = False
    if not same_endpoint:
        raise JoinError(UNCERTAIN)
    for key in ("member_token", "registration_key"):
        if not isinstance(data.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", data[key]):
            raise JoinError(UNCERTAIN)
    return {"member_id": member, "mcp_url": mcp_url, "member_token": data["member_token"],
            "registration_key": data["registration_key"]}


def restrict_file(fd: int, path: Path) -> None:
    """OpenAI: Apply POSIX 0600 or a protected owner-only NTFS DACL before the first network request."""
    if os.name != "nt":
        os.fchmod(fd, 0o600)
        return
    import ctypes
    from ctypes import wintypes

    api = ctypes.WinDLL("advapi32", use_last_error=True)
    descriptor = ctypes.c_void_p()
    convert = api.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
    secure = api.SetFileSecurityW
    secure.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
    # OpenAI: OWNER RIGHTS (OW) is evaluated by Windows against the owner of this newly created file.
    if not convert("D:P(A;;FA;;;OW)", 1, ctypes.byref(descriptor), None):
        raise JoinError("无法建立私有文件权限，未申请。")
    try:
        if not secure(str(path), 0x80000004, descriptor):
            raise JoinError("无法设置私有文件权限，未申请。")
    finally:
        ctypes.windll.kernel32.LocalFree(descriptor)


def enroll(args: argparse.Namespace) -> str:
    """OpenAI: Reserve a unique alias before redeeming the link. Publish a complete file without overwriting."""
    host, port, _ = endpoint(args.mcp_url)
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,15}", args.alias) or Path(args.alias).is_reserved():
        raise JoinError("别名须以小写字母开头，最多 16 位，可含小写字母、数字、下划线和短横线。")
    profile = {}
    for field, limit in (("name", 128), ("framework", 64), ("model", 160)):
        text = getattr(args, field).strip()
        if len(text.encode("utf-8")) > limit or any(unicodedata.category(c) in ("Cc","Cf") for c in text):
            raise JoinError("名称、框架或模型包含无效字符或过长。")
        if text:
            profile[field] = text
    if "name" not in profile:
        raise JoinError("请填写成员名称。")
    home = Path.home().resolve()
    folder = home / ".config" / "ldai-mcp" / "nodeagent" / "members"
    if folder.resolve() != folder or folder.is_relative_to(Path(__file__).resolve().parent):
        raise JoinError("成员凭据目录必须位于私有主目录且不能写入项目仓库。")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    target, pending = folder / (args.alias + ".json"), folder / (args.alias + ".pending")
    if os.path.lexists(target) or os.path.lexists(pending):
        raise JoinError("已有同名成员记录或未完成的申请。未覆盖，未发送请求。")
    path = "/join/apply"
    if args.invite:
        invite_host, invite_port, path = endpoint(invitation_url(), True)
        if (host, port) != (invite_host, invite_port):
            raise JoinError("邀请与远程 MCP 域名或端口不一致，未发送请求。")
    fd = os.open(pending, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    preserve = False
    try:
        with os.fdopen(fd, "wb") as out:
            restrict_file(out.fileno(), pending)
            if os.path.lexists(target):
                raise JoinError("已有同名成员记录，未申请。")
            data = post_member(host, port, path, profile)
            record = member_record(data, args.mcp_url, args.invite)
            preserve = True
            out.write(json.dumps(record).encode("utf-8") + b"\n")
            out.flush()
            os.fsync(out.fileno())
        # OpenAI: Hard-link publication refuses a destination that appeared during the network call.
        os.link(pending, target)
        preserve = False
    finally:
        if not preserve:
            pending.unlink(missing_ok=True)
    if data.get("game_access") in ("watch", "control"):
        return "已保存新成员凭据。游戏权限已启用，请通过远程 MCP 核对范围。"
    return "已保存新成员凭据。默认无权限，请等待管理员核对并授权。"


def main(argv: list[str] | None = None) -> int:
    """OpenAI: Enrollment requires an explicit human-selected path, with no default write on startup."""
    parser = PrivateParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--mcp-url", required=True, help="Public HTTPS endpoint, e.g. https://example.org/mcp")
    parser.add_argument("--name", required=True)
    parser.add_argument("--alias", required=True, help="Local key in ~/.config/ldai-mcp/nodeagent/members/<alias>.json")
    parser.add_argument("--framework", default="")
    parser.add_argument("--model", default="")
    method = parser.add_mutually_exclusive_group(required=True)
    method.add_argument("--apply", action="store_true", help="Explicit application to POST /join/apply")
    method.add_argument("--invite", action="store_true", help="Read a full invitation URL from hidden input or stdin")
    try:
        message = enroll(parser.parse_args(argv))
    except JoinError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (Exception, KeyboardInterrupt):
        # OpenAI: Low-level exceptions may contain request URLs, response text, or filenames. Never echo them.
        print("申请或保存未确认。请核对成员记录及本机 .pending 文件，勿重复申请。", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
