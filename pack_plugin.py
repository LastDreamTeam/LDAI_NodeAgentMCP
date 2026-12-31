# SPDX-License-Identifier: AGPL-3.0-only
"""Build an account plugin archive from the explicit portable source tree."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from direct import endpoint as normalize_url

ROOT = Path(__file__).resolve().parent
FILES = ("plugin.json", "mcp.json", "skills/nodeagent/SKILL.md", "assets/nodeagent.svg")


def package(destination: Path, endpoint: str | None = None) -> Path:
    """Build a reproducible remote package without importing local MCP profiles."""
    folder = ROOT / "plugin"
    sources = {}
    for name in FILES:
        path = folder / name
        if path.resolve() != path or not path.is_file():
            raise ValueError("Expected a regular file under plugin/")
        sources[name] = path.read_bytes()
    manifest = json.loads(sources["plugin.json"])
    config = json.loads(sources["mcp.json"])
    server = config["mcpServers"]["nodeagent"]
    if server["type"] != "streamable-http" or server["extensions"]["com.openai"]["auth"]["type"] != "oauth":
        raise ValueError("Expected remote OAuth")
    server["url"] = normalize_url(endpoint or server["url"])
    sources["mcp.json"] = (json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode()
    destination.mkdir(exist_ok=True, parents=True)
    archive = destination / ("nodeagent-" + manifest["version"] + ".zip")
    if archive.is_symlink():
        raise ValueError("Refusing a linked archive")
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as result:
        for name, data in sources.items():
            item = ZipInfo(name, (2026, 12, 31, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            result.writestr(item, data, compress_type=ZIP_DEFLATED)
    with ZipFile(archive) as result:
        if result.testzip() or tuple(result.namelist()) != FILES:
            raise ValueError("Archive verification failed")
    return archive


def main() -> None:
    """Print the generated path. Changing the endpoint does not edit repository files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Public HTTPS URL ending in /mcp")
    args = parser.parse_args()
    print(package(ROOT / "dist", args.url))


if __name__ == "__main__":
    main()
