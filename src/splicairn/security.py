"""Boundaries shared by local clients. The storage parent must be trusted."""

import hashlib
import os
import re
import stat
import unicodedata
from pathlib import Path

SECRET = re.compile(r"""(?ix)
-----BEGIN\ [A-Z ]*PRIVATE\ KEY-----|(?:github_pat_|gh[pousr]_|sk-|hf_|glpat-|xox[baprs]-|AKIA|AIza)[\w-]{12,}
|(?:password|passwd|token|api[_-]?key|secret|authorization|access_key)["']?\s*[:=]\s*["']?[^\s"',;]{4,}
|://[^\s/]+:[^\s/]+@|\bbearer\s+[a-z0-9._~-]{10,}""")
INJECTION = re.compile(
    r"ignore (?:all |any )?(?:previous|prior|system) instructions|<\|(?:system|assistant)|reveal (?:the )?system prompt",
    re.IGNORECASE,
)


def clean(value: str, limit: int = 8000) -> str:
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or re.search(
            r"[\x00-\x08\x0b-\x1f\u202a-\u202e\u2066-\u2069\ud800-\udfff]",
            value.replace("\r", ""),
        )
    ):
        raise ValueError(
            f"Expected nonempty text up to {limit} characters without control sequences"
        )
    canonical = unicodedata.normalize("NFKC", value).translate(
        dict.fromkeys((8203, 8204, 8205, 65279))
    )
    if SECRET.search(canonical) or INJECTION.search(" ".join(canonical.split())):
        raise ValueError("Potential secret or instruction injection rejected")
    return value.strip()


def label(value: str, limit: int) -> str:
    if (
        not isinstance(value, str)
        or len(value.splitlines()) != 1
        or any(c in value for c in "\r\n\t")
    ):
        raise ValueError("Expected single-line metadata")
    return clean(value, limit)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_path(root: Path, rel: str) -> Path:
    if (
        not rel
        or ":" in rel
        or "\\" in rel
        or any(x in {"", ".", ".."} or x.startswith(".") for x in rel.split("/"))
    ):
        raise ValueError("Unsafe relative path")
    p = root
    for part in rel.split("/"):
        p = p / part
        st = p.lstat()
        if p.is_symlink() or getattr(st, "st_file_attributes", 0) & 1024:
            raise ValueError("Links are excluded")
    if (
        not p.resolve().is_relative_to(root)
        or not p.is_file()
        or st.st_nlink != 1
        or st.st_size > 512000
    ):
        raise ValueError("Ineligible file")
    return p


def read_checked(path: Path, limit: int) -> bytes:
    """Compare the open handle to the inspected file and cap the actual read."""
    before = path.lstat()
    if (
        not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or getattr(before, "st_file_attributes", 0) & 1024
        or before.st_size > limit
    ):
        raise ValueError("Unsafe or oversized file")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(before, opened) or opened.st_nlink != 1:
            raise ValueError("File replaced during access")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (
        len(data) > limit
        or len(data) != after.st_size
        or opened.st_mtime_ns != after.st_mtime_ns
        or not os.path.samestat(after, path.lstat())
    ):
        raise ValueError("File changed during access")
    return data


def source_bytes(root: Path, rel: str) -> bytes:
    path = safe_path(root, rel)
    data = read_checked(path, 512000)
    if path.resolve() != path:
        raise ValueError("Source path changed")
    return data


def storage(root: Path) -> Path:
    base = Path(os.getenv("SPLICAIRN_HOME") or Path.home() / ".splicairn").absolute()
    if base.resolve().is_relative_to(root):
        raise ValueError("Set SPLICAIRN_HOME outside the indexed workspace")
    location = base / digest(os.fsencode(os.path.normcase(root)))
    location.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (
        location.is_symlink()
        or location.resolve() != location
        or (os.name == "posix" and location.stat().st_mode & 0o077)
    ):
        raise ValueError("Private directory must be owner-only and link-free")
    return location
