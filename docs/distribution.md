# Where to find Splicairn

Splicairn is free, MIT licensed and local-first. Start with the [installation guide](guide.md) and [client setup](clients.md).

| Destination | What you get |
|---|---|
| [PyPI](https://pypi.org/project/splicairn/) | `pip install splicairn` |
| [GitHub Releases](https://github.com/Mustafa-elsherif/splicairn/releases/latest) | Wheel, source archive, install scripts, MCP bundle, server metadata, checksums and software inventory |
| [MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.Mustafa-elsherif/splicairn) | The `io.github.Mustafa-elsherif/splicairn` listing, published from the release bundle metadata |
| [GitHub Container Registry](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) | Linux amd64 image `ghcr.io/mustafa-elsherif/splicairn`, built from the release wheel |
| [Project website](https://mustafa-elsherif.github.io/splicairn/) | Overview and a [static demo](https://mustafa-elsherif.github.io/splicairn/demo/) |

## One-line install

The release carries `install.ps1` and `install.sh`. Each installs that release's wheel with uv, pipx or `pip --user` and runs `splicairn doctor`. The commands are in the [guide](guide.md#one-line-install). `packaging/bundle.py` writes both scripts with the release version stamped in, and CI runs them against the freshly built wheel on Windows and macOS.

## Publishing a release

The [publish workflow](../.github/workflows/publish.yml) runs only on demand from `main`. It needs two inputs: `destination`, which is `mcp`, `container` or `pypi`, and `version`, the released version without the leading `v`. Before publishing, it confirms the GitHub release is final and not a prerelease, downloads its assets and checks them against `SHA256SUMS`. PyPI uses a trusted publisher, so the workflow holds no token, and it uploads the release wheel and sdist unchanged. Splicairn is on PyPI from 1.0.0.

Splicairn has no analytics script, tracking pixel, account integration or usage reporting.
