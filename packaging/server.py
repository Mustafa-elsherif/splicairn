"""Read-only entry point for desktop clients. Never infer the root from cwd."""

import sys
from pathlib import Path

from splicairn import Engine
from splicairn.protocol import server

if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_absolute():
        raise SystemExit("Select an absolute path to an initialized workspace.")
    server(Engine(sys.argv[1])).run(transport="stdio")
