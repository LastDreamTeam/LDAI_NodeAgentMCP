# SPDX-License-Identifier: AGPL-3.0-only
"""Check remote plugin packaging independently of operator configuration."""
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from pack_plugin import FILES, ROOT, package


class ArchiveTest(unittest.TestCase):
    def test_portable(self):
        """Check all shipped files, repeated builds, and self-hosting without credential injection."""
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            data = package(dest).read_bytes()
            self.assertEqual(data, package(dest).read_bytes())
            with ZipFile(package(dest)) as z:
                self.assertEqual(tuple(z.namelist()), FILES)
                for name in FILES:
                    self.assertEqual(z.read(name), (ROOT / "plugin" / name).read_bytes())
            with ZipFile(package(dest, "https://example.org/mcp")) as z:
                server = json.loads(z.read("mcp.json"))["mcpServers"]["nodeagent"]
                self.assertEqual(server["url"], "https://example.org/mcp")
                self.assertNotIn("headers", server)
                self.assertEqual(server["extensions"]["com.openai"]["auth"]["client"], {"mode": "dcr"})
