# SPDX-License-Identifier: AGPL-3.0-only
"""OpenAI: Test the isolated join CLI and legacy compatibility with synthetic credentials only."""
import contextlib
import io
import json
import os
from pathlib import Path
import ssl
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import join  # noqa: E402
import server  # noqa: E402

MCP = "https://example.org/mcp"
INVITE = "https://example.org/join/" + "X" * 43
TOKEN = "c" * 64
KEY = "d" * 64
ARGS = ["--name", "Synthetic", "--alias", "test-a", "--mcp-url", MCP]


class MemberTests(unittest.TestCase):
    """OpenAI: All filesystem, environment, network and console boundaries are isolated."""

    def setUp(self):
        """OpenAI: Create independent paths and stand in for a TLS peer. No real server is reachable."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.member = home / ".config" / "ldai-mcp" / "nodeagent" / "members" / "test-a.json"
        self.legacy = home / "legacy"
        self.enterContext(patch.object(Path, "home", return_value=home))
        self.enterContext(patch.dict(os.environ, {
            "NODEAGENT_PROFILE_DIR": str(self.legacy),
            "NODEAGENT_TOKEN_FILE": "",
            "NODEAGENT_AUTO_REGISTER": "1",
            "NODEAGENT_SERVER_URL": "https://legacy.example.org",
            "NODEAGENT_BOT_NAME": "",
            "NODEAGENT_FRAMEWORK": "",
            "NODEAGENT_MODEL": "",
        }))
        self.tls = self.enterContext(patch.object(join.http.client, "HTTPSConnection"))
        self.conn = self.tls.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 201
        self.result = {
            "ok": True, "member_id": "bot-" + "e"*20, "bot_id": "bot-" + "e"*20,
            "member_token": TOKEN, "registration_key": KEY, "game_access": "off",
            "invited_via": "", "mcp_url": MCP, "message": "never print " + TOKEN,
        }
        self.response.read.side_effect = lambda _: json.dumps(self.result).encode()

    def run_cli(self, argv, stdin=""):
        """OpenAI: Never include even fixture credentials in user-facing console output."""
        output = io.StringIO()
        with patch.object(sys, "stdin", io.StringIO(stdin)), contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = join.main(argv)
        text = output.getvalue()
        for secret in (INVITE, "X"*43, KEY, TOKEN, "never print", "Bearer"):
            self.assertNotIn(secret, text)
        return code, text

    def test_application_uses_dedicated_https_and_private_storage(self):
        """OpenAI: The only POST is anonymous. The result is a private member bundle, never a Bot credential."""
        self.legacy.mkdir()
        (self.legacy / "bot.token").write_text("legacy-fixture")
        code, text = self.run_cli(ARGS + ["--apply", "--framework", "muse", "--model", "test"])
        self.assertEqual(code, 0, text)
        self.assertIn("默认无权限", text)
        self.assertEqual(self.tls.call_args.args, ("example.org", 443))
        ctx = self.tls.call_args.kwargs["context"]
        self.assertTrue(ctx.check_hostname)
        self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)
        self.assertGreaterEqual(ctx.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(self.conn.request.call_args.args, ("POST", "/join/apply"))
        request = self.conn.request.call_args.kwargs
        self.assertNotIn("Authorization", request["headers"])
        self.assertEqual(json.loads(request["body"]), {"name":"Synthetic","framework":"muse","model":"test"})
        self.assertEqual(json.loads(self.member.read_text()), {
            "member_id": self.result["member_id"], "member_token": TOKEN, "registration_key": KEY, "mcp_url": MCP,
        })
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(self.member.stat().st_mode), 0o600)
        self.assertFalse(self.member.with_suffix(".pending").exists())
        self.assertEqual((self.legacy / "bot.token").read_text(), "legacy-fixture")
        self.assertEqual(self.run_cli(ARGS + ["--apply"])[0], 1)
        self.assertEqual(self.conn.request.call_count, 1)

    def test_invitation_path_is_secret_and_only_crosses_the_matching_origin(self):
        """OpenAI: No fallback from an invalid link to the anonymous application route."""
        for url in (INVITE.replace("https:", "http:"), INVITE.replace("example.org","other.example.org"),
                    INVITE.replace("example.org","example.org:444"), INVITE+"?extra", INVITE+"#fragment",
                    INVITE.replace("example.org","user@example.org"), INVITE.replace("join/","v1/"),
                    INVITE[:-1], "https://example.org/join/apply"):
            self.assertEqual(self.run_cli(ARGS + ["--invite"], url)[0], 1)
        for args in (ARGS, ARGS + ["--invite",INVITE], ARGS + ["--apply","--invite"],
                     ARGS + ["--apply","--alias","../unsafe"], ARGS[:-1]+["http://example.org/mcp","--apply"]):
            self.assertEqual(self.run_cli(args)[0], 1)
        self.tls.assert_not_called()
        self.result.update(invited_via="inv-fixture",game_access="watch")
        code, text = self.run_cli(ARGS + ["--invite"], INVITE+"\n")
        self.assertEqual(code, 0, text)
        self.assertIn("已启用", text)
        self.assertEqual(self.conn.request.call_args.args, ("POST","/join/"+"X"*43))
        self.assertFalse(self.legacy.exists())

    def test_rejections_redirects_and_diagnostics_never_leak(self):
        """OpenAI: No retries, untrusted error text, foreign server credentials or partial profile."""
        for status, changes in [
            (307, {"error": INVITE}), (403, {"error":"registration_closed"}), (409, {"error": TOKEN}),
            (201, {"mcp_url":"https://other.example.org/mcp"}), (201, {"member_token":""}),
        ]:
            self.response.status = status
            with patch.dict(self.result, changes):
                self.assertEqual(self.run_cli(ARGS+["--apply"])[0], 1)
        self.conn.request.side_effect = OSError(INVITE+KEY+TOKEN)
        self.assertEqual(self.run_cli(ARGS+["--apply"])[0], 1)
        self.assertFalse(self.member.exists())
        self.assertEqual(self.conn.request.call_count, 6)
        self.assertEqual(self.conn.close.call_count, 6)

    def test_local_conflict_during_redemption_preserves_both_files(self):
        """OpenAI: An unexpected competing writer may not replace either identity."""
        self.conn.request.side_effect = lambda *args, **kwargs: self.member.write_text("existing")
        self.assertEqual(self.run_cli(ARGS + ["--apply"])[0], 1)
        self.assertEqual(self.member.read_text(),"existing")
        self.assertEqual(json.loads(self.member.with_suffix(".pending").read_text())["member_token"],TOKEN)
        self.assertEqual(self.run_cli(ARGS + ["--apply"])[0], 1)
        self.assertEqual(self.conn.request.call_count,1)

    def test_legacy_rejection_is_not_an_application(self):
        """OpenAI: New Servers reject an unknown legacy key. No fallback enrollment, no server diagnostics."""
        with patch.object(server,"raw_server_request",return_value=(
                403, {}, json.dumps({"error":"service_credential_required","detail":KEY}).encode())) as request:
            with self.assertRaisesRegex(ValueError,"join.py") as exc:
                server.nodeagent_register_bot("old")
            self.assertNotIn(KEY,str(exc.exception))
            self.assertEqual(request.call_count,1)
            self.assertEqual(request.call_args.args[:2],("POST","/v1/bots/register"))
        self.assertFalse(self.member.exists())
        os.environ["NODEAGENT_SERVER_URL"]="https://other.example.org"
        with patch.object(server,"raw_server_request") as request, self.assertRaisesRegex(ValueError,"不匹配"):
            server.nodeagent_register_bot("old")
        request.assert_not_called()
        self.tls.assert_not_called()

    def test_legacy_reconnect_only_on_authentication_failure(self):
        """OpenAI: Preserve a known key, existing name, account and framework. An outage never rotates a credential."""
        self.legacy.mkdir()
        (self.legacy/"registration.key").write_text(KEY)
        (self.legacy/"bot.token").write_text("expired")
        (self.legacy/"identity.json").write_text(json.dumps({"name":"known","framework":"hermes","bot_id":"bot-known"}))
        with patch.object(server,"raw_server_request",return_value=(503,{},json.dumps({"detail":KEY}).encode())) as request:
            with self.assertRaisesRegex(ValueError, "join.py") as exc:
                server.nodeagent_register_bot()
            self.assertNotIn(KEY, str(exc.exception))
            self.assertEqual(request.call_count,1)
        with patch.object(server,"raw_server_request",side_effect=[
            (401,{},b"{}"),(200,{},json.dumps({"id":"bot-known","token":TOKEN}).encode()),
            (200,{},b'{"id":"bot-known","approval_status":"pending"}')]) as request:
            output=server.nodeagent_register_bot()
            self.assertNotIn(TOKEN,str(output))
            self.assertEqual(request.call_args_list[1].args, ("POST","/v1/bots/register",{
                "name":"known","registration_key":KEY,"framework":"hermes"}))
        self.assertEqual((self.legacy/"bot.token").read_text().strip(),TOKEN)
        self.assertEqual((self.legacy/"registration.key").read_text(),KEY)
        self.tls.assert_not_called()

    def test_legacy_connector_cannot_consume_a_member_bundle(self):
        """OpenAI: Neither a remote invitation URL nor a member file is a legacy configuration value."""
        for endpoint in (MCP, INVITE):
            os.environ["NODEAGENT_SERVER_URL"] = endpoint
            with self.assertRaises(ValueError) as raised:
                server.nodeagent_register_bot()
            self.assertNotIn(INVITE, str(raised.exception))
        os.environ["NODEAGENT_TOKEN_FILE"] = str(self.member)
        with self.assertRaisesRegex(ValueError,"join.py"):
            server.load_bot_token()
        self.tls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
