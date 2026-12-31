# SPDX-License-Identifier: AGPL-3.0-only
"""OpenAI: Offline checks for the dependency-free direct connector and its anonymous GET contract."""
import contextlib
import http.client
import io
import json
from pathlib import Path
import ssl
import sys
import tomllib
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import direct  # noqa: E402

ORIGIN = "https://example.org:9443"
URL = ORIGIN + "/mcp"
PRIVATE = "synthetic-do-not-print"


class DirectTests(unittest.TestCase):
    """OpenAI: All TLS requests end at a local mock. Inputs and responses contain no real secrets."""

    def setUp(self):
        """OpenAI: Match the three NodeAgent public responses without invoking its registration endpoints."""
        self.tls = self.enterContext(patch.object(http.client, "HTTPSConnection"))
        self.replies = [Mock(status=401), Mock(status=200), Mock(status=200)]
        self.replies[0].getheader.return_value = f'Bearer resource_metadata="{ORIGIN}{direct.RESOURCE}", scope="mcp"'
        self.tls.return_value.getresponse.side_effect = self.replies
        self.resource = {
            "resource": URL, "authorization_servers": [ORIGIN], "scopes_supported": ["mcp"],
            "bearer_methods_supported": ["header"],
        }
        self.issuer = {
            "issuer": ORIGIN, "registration_endpoint": ORIGIN + "/oauth/register",
            "authorization_endpoint": ORIGIN + "/oauth/authorize", "token_endpoint": ORIGIN + "/oauth/token",
            "code_challenge_methods_supported": ["S256"], "grant_types_supported": ["authorization_code", "refresh_token"],
            "response_types_supported": ["code"], "token_endpoint_auth_methods_supported": ["none", "client_secret_basic"],
            "scopes_supported": ["mcp"],
        }
        for reply, obj in zip(self.replies[1:], (self.resource, self.issuer)):
            reply.getheader.return_value = "application/json; charset=utf-8"
            reply.read.side_effect = lambda limit, doc=obj: json.dumps(doc).encode()[:limit]

    def cli(self, *args, status=0):
        """OpenAI: Capture both streams and verify the command never echoes unsolicited remote or private values."""
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            try:
                actual = direct.main(list(args))
            except SystemExit as exc:
                actual = exc.code
        self.assertEqual(actual, status, error.getvalue())
        self.assertNotIn(PRIVATE, output.getvalue() + error.getvalue())
        if status:
            self.assertEqual(output.getvalue(), "")
            self.assertTrue(error.getvalue())
        return output.getvalue(), error.getvalue()

    def test_offline_generation(self):
        """OpenAI: Confirm host-specific shapes, an isolated default, and absence of any network operation."""
        self.assertEqual(direct.DEFAULT_URL, "https://nodeagent.vsingers.com/mcp")
        for host in direct.HOSTS:
            with self.subTest(host=host):
                result, error = self.cli(host, "--url", URL)
                self.assertEqual(error, "")
                self.assertIn(URL, result)
                if host in ("codex", "grok"):
                    self.assertEqual(tomllib.loads(result), {"mcp_servers": {"nodeagent": {"url": URL}}})
                elif host == "hermes":
                    self.assertEqual(result, f'mcp_servers:\n  nodeagent:\n    url: "{URL}"\n    auth: oauth\n')
                elif host == "dsh":
                    self.assertIn("@deepseek-ai/dsh-mcp-manager", result)
                    self.assertIn("transport: streamable-http", result)
                    self.assertIn("credentialKey: mcp-client/nodeagent", result)
                elif host in ("chatgpt", "other"):
                    self.assertIn("DCR", result)
                    self.assertEqual("NodeAgent Direct" in result, host == "chatgpt")
                    if host == "chatgpt":
                        self.assertIn("Open in desktop app", result)
                        self.assertIn("Add custom MCP server", result)
                else:
                    entry = {"serverUrl" if host == "antigravity" else "url": URL}
                    if host in ("claude", "vscode"):
                        entry["type"] = "http"
                    self.assertEqual(json.loads(result), {"mcpServers": {"nodeagent": entry}})
        self.assertIn(direct.DEFAULT_URL, self.cli("codex")[0])
        self.assertIn("https://[::1]:9443/mcp", self.cli("codex", "--url", "https://[::1]:9443/mcp")[0])
        self.tls.assert_not_called()

    def test_invalid_cli_never_echoes_or_contacts(self):
        """OpenAI: Reject credentials, non-HTTPS, ambiguous authorities, arbitrary paths and malformed options."""
        for url in (
            "http://example.org/mcp", "https://example.org", URL + "/", URL + "?", URL + "#",
            URL + "?token=" + PRIVATE, URL + "#" + PRIVATE, f"https://user:{PRIVATE}@example.org/mcp",
            "https://example.org:8888/mcp", "https://example.org:0/mcp", "https://example.org:65536/mcp",
            "https://example.org:/mcp", "https://example..org/mcp", "https://[::1]example.org/mcp",
            "https://x/mcp\n", 'https://x"/mcp', "https://x\\y/mcp", "https://x/%6dcp", "https://x/join/" + PRIVATE,
        ):
            with self.subTest(url=url):
                self.cli("codex", "--url", url, "--check", status=2)
        self.cli(status=2)
        self.cli(PRIVATE, status=2)
        self.cli("codex", "--token", PRIVATE, status=2)
        self.tls.assert_not_called()

    def test_check_only_gets_public_documents(self):
        """OpenAI: No POST, proxy credentials, redirects, token exchange, response-body echo or config pollution."""
        out, error = self.cli("--check", "--url", URL)
        self.assertIn("401", out)
        self.assertEqual(error, "")
        conn = self.tls.return_value
        self.assertEqual(len(self.tls.call_args_list), 3)
        for call in self.tls.call_args_list:
            self.assertEqual(call.args, ("example.org", 9443))
            self.assertTrue(call.kwargs["context"].check_hostname)
            self.assertEqual(call.kwargs["context"].verify_mode, ssl.CERT_REQUIRED)
            self.assertGreater(call.kwargs["timeout"], 0)
        self.assertEqual([c.args for c in conn.request.call_args_list],
                         [("GET", "/mcp"), ("GET", direct.RESOURCE), ("GET", direct.ISSUER)])
        for call in conn.request.call_args_list:
            self.assertEqual(call.kwargs, {"headers": {"Host": "example.org:9443", "Accept": "application/json"}})
        self.assertEqual(conn.close.call_count, 3)
        self.replies[0].read.assert_not_called()
        for reply in self.replies[1:]:
            reply.read.assert_called_once_with(direct.MAX_DOCUMENT + 1)

    def test_check_and_generate(self):
        """OpenAI: Keep status on stderr and produce machine-readable stdout only after verification."""
        out, error = self.cli("cursor", "--url", URL, "--check")
        self.assertEqual(json.loads(out)["mcpServers"]["nodeagent"]["url"], URL)
        self.assertIn("401", error)

    def test_redirect_rejected_at_every_step(self):
        """OpenAI: Never follow a Location, including same-origin redirects."""
        for i, reply in enumerate(self.replies):
            self.tls.reset_mock()
            self.tls.return_value.getresponse.side_effect = self.replies
            old = reply.status
            reply.status = 307
            self.assertIn("重定向", self.cli("codex", "--check", "--url", URL, status=1)[1])
            self.assertEqual(self.tls.call_count, i + 1)
            reply.status = old

    def test_unauthenticated_challenge(self):
        """OpenAI: An unprotected endpoint or a challenge pointing to another issuer is a failure."""
        self.replies[0].status = 200
        self.cli("--check", "--url", URL, status=1)
        self.replies[0].status = 401
        self.replies[0].getheader.return_value = f'Bearer resource_metadata="https://example.com/{PRIVATE}", scope="mcp"'
        self.tls.return_value.getresponse.side_effect = self.replies
        self.cli("--check", "--url", URL, status=1)
        self.assertEqual(self.tls.call_count, 2)

    def test_metadata_mismatch(self):
        """OpenAI: Compare exact resource, issuer and endpoint identities. Reject missing proof-key support."""
        for document, field, invalid in (
            (self.resource, "resource", URL + "/other"),
            (self.resource, "authorization_servers", ["https://example.com"]),
            (self.issuer, "issuer", "https://example.com"),
            (self.issuer, "registration_endpoint", None),
            (self.issuer, "token_endpoint", "https://example.com/" + PRIVATE),
            (self.issuer, "code_challenge_methods_supported", ["plain"]),
            (self.issuer, "scopes_supported", "mcp"),
        ):
            with self.subTest(field=field), patch.dict(document, {field: invalid}):
                self.tls.return_value.getresponse.side_effect = self.replies
                self.cli("--check", "--url", URL, status=1)

    def test_bounded_responses_and_errors(self):
        """OpenAI: Do not emit untrusted server text, including diagnostic exception contents."""
        with patch.object(ssl.SSLContext, "load_default_certs", side_effect=OSError(PRIVATE)):
            self.cli("--check", "--url", URL, status=1)
        self.tls.assert_not_called()
        for data in (b" " * (direct.MAX_DOCUMENT + 1), PRIVATE.encode(), b"[]", b"\xff"):
            self.tls.return_value.getresponse.side_effect = self.replies
            self.replies[1].read.side_effect = [data]
            self.cli("--check", "--url", URL, status=1)
        for exc in (ssl.SSLError(PRIVATE), TimeoutError(PRIVATE), http.client.BadStatusLine(PRIVATE)):
            self.tls.return_value.getresponse.side_effect = exc
            self.cli("--check", "--url", URL, status=1)


if __name__ == "__main__":
    unittest.main()
