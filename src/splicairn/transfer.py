"""Versioned optional encryption for portable handoffs. No key persistence in state."""

import os
from pathlib import Path

from .security import read_checked

MAGIC = b"Splicairn-transfer-v1\x00"
MAX = 4_000_000


def new_key(path):
    with open(path, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as f:
        f.write(os.urandom(32))


def _cipher(key):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as e:
        raise RuntimeError("Install the secure extra for protected transfers") from e
    path = Path(key)
    if os.name == "posix" and path.stat().st_mode & 0o077:
        raise ValueError("Use an owner-only key file")
    material = read_checked(path, 32)
    if len(material) != 32:
        raise ValueError("Expected a 32-byte transfer key")
    return AESGCM(material)


def save(path, content, key):
    if key is not None:
        nonce = os.urandom(12)
        content = MAGIC + nonce + _cipher(key).encrypt(nonce, content, MAGIC)
    with open(path, "xb", opener=lambda p, f: os.open(p, f, 0o600)) as file:
        file.write(content)


def load(path, key):
    data = read_checked(Path(path), MAX + len(MAGIC) + 28)
    if key is None:
        if data.startswith(MAGIC):
            raise ValueError("A transfer key is required")
        if len(data) > MAX:
            raise ValueError("Transfer too large")
        return data
    if not data.startswith(MAGIC) or len(data) < len(MAGIC) + 28:
        raise ValueError("Expected an encrypted transfer")
    cipher = _cipher(key)
    from cryptography.exceptions import InvalidTag

    raw = data[len(MAGIC) :]
    try:
        return cipher.decrypt(raw[:12], raw[12:], MAGIC)
    except InvalidTag as e:
        raise ValueError("Transfer authentication failed") from e
