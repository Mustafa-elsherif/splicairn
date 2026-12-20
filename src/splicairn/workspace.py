"""An explicit, process-scoped list of roots. No path registration from HTTP."""

import asyncio
import os
import secrets
import shutil
import sys
import threading
import time
from pathlib import Path

from .app import remember
from .code import scan
from .retrieve import Engine


class Preview:
    def __init__(self):
        self.paths = []
        self.size = 0

    def check(self):
        pass

    def unchanged(self, path, st, _known):
        if st.st_nlink != 1:
            raise ValueError("Linked source")
        self.size += st.st_size
        self.paths.append(path)
        return True


def preview(engine):
    selection = Preview()
    _, _, skipped = scan(engine.root, {}, tracker=selection)
    return {
        "count": len(selection.paths),
        "bytes": selection.size,
        "paths": selection.paths[:50],
        "skipped": skipped,
    }


def choose_directory(arabic=False):
    """Invoked only from a launcher that explicitly enabled the OS picker."""
    from tkinter import Tk, filedialog

    window = Tk()
    window.withdraw()
    try:
        return filedialog.askdirectory(
            parent=window,
            mustexist=True,
            initialdir=str(Path.cwd()),
            title="اختر مجلد مشروع محلي للسماح بالوصول إليه"
            if arabic
            else "Authorize a local project folder for Splicairn",
        )
    finally:
        window.destroy()


class Workspace:
    def __init__(self, engines=(), sample=None, *, picker=False, models="auto"):
        self.picker = picker
        self.models = models
        self.lock = threading.Lock()
        self.items = {}
        self.sample = sample
        self.identity = {}
        for engine in engines:
            if engine.root in self.identity:
                raise ValueError("Duplicate project")
            self.items[secrets.token_hex(12)] = engine
            self.identity[engine.root] = engine.root.stat()

    def choose(self, arabic=False):
        if not self.picker or not self.lock.acquire(False):
            raise ValueError("Picker unavailable")
        try:
            if len(self.items) >= 17:
                raise ValueError("Project limit reached")
            folder = choose_directory(arabic)
            if not folder:
                return None
            if folder.startswith(("//", chr(92) * 2)):
                raise ValueError("Use a local folder")
            path = Path(folder).absolute()
            if path.parent == path or path.resolve(strict=True) != path:
                raise ValueError("Choose a link-free project directory")
            for key, e in self.items.items():
                if e.root == path:
                    return key
            engine = Engine(path, models=self.models)
            key = secrets.token_hex(12)
            self.identity[path] = path.stat()
            self.items[key] = engine
            remember(path)
            return key
        finally:
            self.lock.release()

    def resolve(self, key):
        if not isinstance(key, str) or key not in self.items:
            raise ValueError("Unauthorized project")
        engine = self.items[key]
        if engine.root.resolve(strict=True) != engine.root or not os.path.samestat(
            engine.root.stat(), self.identity[engine.root]
        ):
            raise ValueError("Project path changed. Restart launcher")
        return engine

    def listing(self):
        projects = []
        for key, engine in list(self.items.items()):
            with engine.db() as db:
                meta = metadata(db)
            projects.append(
                dict(
                    key=key,
                    name=engine.root.name,
                    path=str(engine.root),
                    sample=engine.root == self.sample,
                    **meta,
                )
            )
        return sorted(projects, key=lambda item: item["opened"], reverse=True)


def metadata(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='project_times'").fetchone():
        return {
            "opened": 0,
            "refreshed": 0,
            **dict(db.execute("SELECT name,stamp FROM project_times")),
        }
    return {"opened": 0, "refreshed": 0}


def opened(engine):
    from .project import mark_time

    with engine.db(True) as db:
        mark_time(db, "opened", time.time())


def launch(args):
    from .browser import serve
    from .sample import seed

    if len(args.project) > 16:
        raise ValueError("Choose up to 16 project roots")
    models = None if args.lexical else "auto"
    engines = [Engine(path, args.session, models) for path in args.project]
    if engines:
        remember(*(e.root for e in engines))
    sample = None
    if args.sample:
        sample = Path(args.sample).absolute()
        if sample.resolve() != sample or any(e.root == sample for e in engines):
            raise ValueError("Use a separate link-free sample directory")
        if not sample.exists() or not any(sample.iterdir()):
            seed(sample)
        demo = Engine(sample, args.session, models)
        with demo.db() as db:
            if not db.execute(
                "SELECT 1 FROM docs WHERE session='dispatch-01' LIMIT 1"
            ).fetchone():
                raise ValueError("Use an empty sample directory")
        engines.append(demo)
    serve(
        None,
        args.port,
        manage=args.manage,
        open_browser=not args.no_browser,
        workspace=Workspace(engines, sample, picker=args.allow_picker, models=models),
    )


HOSTS = {
    "Codex": "codex",
    "Claude Code": "claude",
    "Cursor": "cursor",
    "VS Code": "code",
    "Gemini CLI": "gemini",
}


def configuration(engine, events=False, checkpoint=False):
    if type(events) is not bool or type(checkpoint) is not bool:
        raise ValueError("Invalid permissions")
    args = ["-P", "-m", "splicairn", "--root", str(engine.root)]
    if engine.models is None:
        args.append("--lexical")
    args += ["mcp"]
    if events:
        args.append("--allow-events")
    if checkpoint:
        args.append("--allow-checkpoint")
    env = {
        "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        "HF_HUB_OFFLINE": "1",
        "HF_DATASETS_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    }
    for name in ("SPLICAIRN_HOME", "SPLICAIRN_MODELS"):
        if name in os.environ:
            env[name] = str(Path(os.environ[name]).resolve())
    return {
        "config": {"command": sys.executable, "args": args, "env": env},
        "hosts": {key: bool(shutil.which(name)) for key, name in HOSTS.items()},
    }


async def discover(engine, events=False, checkpoint=False):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = configuration(engine, events, checkpoint)["config"]
    # Reuse only the trusted launcher environment for the local self-test.
    params["env"].update(
        {
            k: os.environ[k]
            for k in (
                "PYTHONPATH",
                "TEMP",
                "TMP",
                "PYTHONDONTWRITEBYTECODE",
                "PYTHONUTF8",
                "PIP_NO_INDEX",
                "PIP_DISABLE_PIP_VERSION_CHECK",
                "GIT_ALLOW_PROTOCOL",
                "GIT_LFS_SKIP_SMUDGE",
                "GIT_NO_LAZY_FETCH",
                "UV_OFFLINE",
                "UV_PYTHON_DOWNLOADS",
                "UV_NO_SYNC",
            )
            if k in os.environ
        }
    )
    async with (
        asyncio.timeout(35),
        stdio_client(StdioServerParameters(**params)) as streams,
        ClientSession(*streams) as client,
    ):
        await client.initialize()
        result = await client.list_tools()
        return {"tools": [t.name for t in result.tools]}
