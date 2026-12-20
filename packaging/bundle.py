"""Build the desktop bundle and registry metadata from the release tree."""

import hashlib
import json
import re
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/Mustafa-elsherif/splicairn"


def installers(out, version):
    """Write the install scripts with the release version filled in."""
    for name in ("install.ps1", "install.sh"):
        text = Path(__file__).with_name(name).read_text("utf-8")
        (out / name).write_text(
            text.replace("@VERSION@", version), "utf-8", newline="\n"
        )


def build():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    source = (ROOT / "src/splicairn/__init__.py").read_text("utf-8")
    version = re.search(r'^__version__ = "([^"]+)"$', source, re.MULTILINE)[1]
    manifest = {
        "manifest_version": "0.3",
        "name": "splicairn",
        "display_name": "Splicairn",
        "description": "Search local project memory and inspect cited context. Requires uv on PATH.",
        "author": project["authors"][0],
        "version": version,
        "license": "MIT",
        "homepage": project["urls"]["Homepage"],
        "user_config": {
            "workspace": {
                "type": "directory",
                "title": "Reviewed project",
                "description": "Select the project previously indexed with splicairn index. Clients can read its history.",
                "required": True,
            }
        },
        "server": {
            "type": "python",
            "entry_point": "src/server.py",
            "mcp_config": {
                "command": "uv",
                "args": [
                    "run",
                    "--project",
                    "${__dirname}",
                    "--python",
                    "3.12",
                    "python",
                    "${__dirname}/src/server.py",
                    "${user_config.workspace}",
                ],
            },
        },
    }
    runtime = (
        '[project]\nname = "splicairn-desktop"\n'
        f'version = "{version}"\nrequires-python = ">=3.12"\n'
        f"dependencies = {json.dumps(project['dependencies'], indent=2)}\n"
        "[tool.uv]\npackage = false\n"
    )
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    path = out / "splicairn.mcpb"
    with ZipFile(path, "w") as bundle:

        def add(name, content):
            bundle.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)

        add("manifest.json", json.dumps(manifest, indent=2))
        add("pyproject.toml", runtime)
        add("src/server.py", Path(__file__).with_name("server.py").read_text("utf-8"))
        for name in ("LICENSE", "SECURITY.md"):
            add(name, (ROOT / name).read_text("utf-8"))
        for file in sorted((ROOT / "src/splicairn").rglob("*")):
            if file.is_file() and file.suffix in {
                ".py",
                ".json",
                ".js",
                ".html",
                ".css",
                ".svg",
            }:
                add(file.relative_to(ROOT).as_posix(), file.read_text("utf-8"))
    metadata = {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": "io.github.Mustafa-elsherif/splicairn",
        "title": "Splicairn",
        "description": manifest["description"],
        "version": version,
        "repository": {"url": URL, "source": "github"},
        "websiteUrl": project["urls"]["Homepage"],
        "packages": [
            {
                "registryType": "mcpb",
                "identifier": f"{URL}/releases/download/v{version}/{path.name}",
                "fileSha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "transport": {"type": "stdio"},
            }
        ],
    }
    (out / "server.json").write_text(
        json.dumps(metadata, indent=2) + "\n", "utf-8", newline="\n"
    )
    installers(out, version)


if __name__ == "__main__":
    build()
