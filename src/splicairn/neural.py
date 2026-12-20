"""Pinned safetensors only. Inference never resolves remote identifiers."""

import hashlib
import json
import os
import threading
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

SPEC = json.loads(Path(__file__).with_name("models.json").read_text())
DEFAULT = ("mini", "tiny")
LOCK = threading.RLock()


def directory():
    return Path(
        os.getenv(
            "SPLICAIRN_MODELS",
            Path(os.getenv("SPLICAIRN_HOME") or Path.home() / ".splicairn") / "models",
        )
    )


def verified(path, checksum):
    if not path.is_file() or path.is_symlink():
        return False
    with path.open("rb") as f:
        if len(checksum) == 64:
            return hashlib.file_digest(f, "sha256").hexdigest() == checksum
        return (
            path.stat().st_size < 16000000
            and hashlib.sha1(b"blob %d\0" % path.stat().st_size + f.read()).hexdigest()
            == checksum
        )


def _offline():
    return any(
        os.getenv(key, "").strip().lower() in {"1", "true", "yes", "on"}
        for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")
    )


def install(names=DEFAULT):
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.trust_env = False
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=3, backoff_factor=1, status_forcelist=[429, 502, 503, 504]
            )
        ),
    )
    for name in names:
        s = SPEC[name]
        folder = directory().resolve() / name
        if folder.resolve() != folder:
            raise ValueError("Model directory must be link-free")
        folder.mkdir(parents=True, exist_ok=True)
        for f, checksum in s["files"].items():
            p = folder / f
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.parent.resolve() != p.parent.absolute():
                raise ValueError("Model directory must be link-free")
            if verified(p, checksum):
                continue
            if _offline():
                raise FileNotFoundError(
                    f"Offline mode requires a verified local copy of {name}/{f}"
                )
            with NamedTemporaryFile(dir=folder, delete=False) as out:
                temp = Path(out.name)
                try:
                    with session.get(
                        f"https://huggingface.co/{s['repo']}/resolve/{s['revision']}/{f}",
                        timeout=90,
                        stream=True,
                    ) as r:
                        r.raise_for_status()
                        for part in r.iter_content(1024**2):
                            out.write(part)
                            if out.tell() > 1100000000:
                                raise ValueError("Unexpected model size")
                    out.close()
                    if not verified(temp, checksum):
                        raise ValueError("Model integrity failure")
                    temp.replace(p)
                finally:
                    out.close()
                    temp.unlink(missing_ok=True)


class _TokenCounter:
    encoder = "mini"

    def __init__(self, path):
        from tokenizers import Tokenizer

        if not verified(path, SPEC["mini"]["files"]["tokenizer.json"]):
            raise ValueError("Invalid local MiniLM tokenizer")
        self.tokenizer = Tokenizer.from_file(str(path))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()

    def tokens(self, text):
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)


def focus_counter():
    """Count without loading either network. Fall back to UTF-8 bytes offline."""
    configuration()
    path = directory() / "mini" / "tokenizer.json"
    return _counter(path) if path.is_file() else None


_counter = lru_cache(maxsize=2)(_TokenCounter)


class Models:
    def __init__(self, encoder=DEFAULT[0], ranker=DEFAULT[1], device="auto"):
        import torch
        from transformers import (
            AutoModel,
            AutoModelForSequenceClassification,
            AutoTokenizer,
        )

        self.t = torch
        self.encoder = encoder
        self.ranker = ranker
        self.device = (
            (
                "cuda"
                if torch.cuda.is_available()
                and torch.cuda.mem_get_info()[0] > 768 * 1024**2
                else "cpu"
            )
            if device == "auto"
            else device
        )
        self.batch = 32 if self.device == "cuda" else 12
        for k, loader, attr in [
            (encoder, AutoModel, "embed"),
            (ranker, AutoModelForSequenceClassification, "cross"),
        ]:
            folder = directory() / k
            if not all(verified(folder / f, c) for f, c in SPEC[k]["files"].items()):
                raise FileNotFoundError(
                    "Run splicairn models to install verified weights"
                )
            setattr(
                self,
                attr + "_tok",
                AutoTokenizer.from_pretrained(folder, local_files_only=True),
            )
            model = loader.from_pretrained(
                folder, local_files_only=True, use_safetensors=True
            ).eval()
            setattr(self, attr, model)
        try:
            self.embed.to(self.device)
            self.cross.to(self.device)
        except torch.cuda.OutOfMemoryError:
            self._fallback()
        self.cache_key = encoder + SPEC[encoder]["revision"] + ":256:v1"

    def _fallback(self):
        if self.device != "cuda":
            raise RuntimeError("Insufficient memory for neural inference")
        self.embed.cpu()
        self.cross.cpu()
        self.device = "cpu"
        self.batch = 8

    def _batch(self, items, query=None):
        t = self.t
        with LOCK, t.inference_mode():
            try:
                if query is None:
                    batch = self.embed_tok(
                        items,
                        padding=True,
                        truncation=True,
                        max_length=256,
                        return_tensors="pt",
                    ).to(self.device)
                    hidden = self.embed(**batch).last_hidden_state
                    mask = batch.attention_mask.unsqueeze(-1)
                    v = (
                        hidden[:, 0]
                        if self.encoder == "bge"
                        else (hidden * mask).sum(1) / mask.sum(1)
                    )
                    return t.nn.functional.normalize(v.float(), dim=-1).cpu().numpy()
                pairs = self.cross_tok(
                    [query] * len(items),
                    items,
                    padding=True,
                    truncation=True,
                    max_length=320,
                    return_tensors="pt",
                ).to(self.device)
                return self.cross(**pairs).logits.flatten().float().cpu().numpy()
            except t.cuda.OutOfMemoryError:
                self._fallback()
        return self._batch(items, query)

    def run(self, items, query=None):
        order = sorted(range(len(items)), key=lambda i: len(items[i]))
        batch = self.batch if query is None or self.device == "cuda" else 4
        output = np.concatenate(
            [
                self._batch([items[j] for j in order[i : i + batch]], query)
                for i in range(0, len(items), batch)
            ]
        )
        return output[np.argsort(order)]

    def tokens(self, text):
        return len(self.embed_tok.encode(text, add_special_tokens=False, verbose=False))


def configuration():
    device = os.getenv("SPLICAIRN_DEVICE", "auto")
    profile = os.getenv("SPLICAIRN_PROFILE", "mini")
    if device not in {"auto", "cuda", "cpu"} or profile not in {
        "mini",
        "code",
        "multi",
        "int8",
    }:
        raise ValueError(
            "Use device auto, cpu or cuda and profile mini, code, multi or int8"
        )
    return device, profile


def diagnostics():
    device, profile = configuration()
    models = {}
    for k in {*DEFAULT, profile}:
        models[k] = all(
            verified(directory() / k / f, h) for f, h in SPEC[k]["files"].items()
        )
    import torch

    runtime = profile == "mini" or find_spec("onnxruntime") is not None
    multilingual = find_spec("onnxruntime") is not None and (
        models["multi"]
        if "multi" in models
        else _stamp(directory()) is not None
        and all(
            verified(directory() / "multi" / f, h)
            for f, h in SPEC["multi"]["files"].items()
        )
    )
    return {
        "profile_runtime": runtime,
        "device": device,
        "profile": profile,
        "torch": str(torch.__version__),
        "cuda": torch.cuda.is_available(),
        "models_verified": models,
        "multilingual": multilingual,
        "ready": runtime
        and all(models.values())
        and (device != "cuda" or torch.cuda.is_available()),
    }


@lru_cache(maxsize=2)
def _cached(folder, device, profile):
    model = Models(device=device)
    if profile != "mini":
        from .portable import Encoder

        model.profile = Encoder(profile)
    return model


def load():
    device, profile = configuration()
    if not all((directory() / k / "model.safetensors").exists() for k in DEFAULT):
        if profile != "mini":
            raise ValueError("Install mini, tiny and the requested profile first")
        return None
    with LOCK:
        return _cached(directory().resolve(), device, profile)


load.cache_clear = _cached.cache_clear  # type: ignore[attr-defined]  # compatibility with 0.1

_MULTI: dict = {}


def _stamp(folder):
    stamp = []
    for name in SPEC["multi"]["files"]:
        try:
            info = (folder / "multi" / name).stat()
        except OSError:
            return None
        stamp.append((info.st_size, info.st_mtime_ns))
    return tuple(stamp)


def multilingual():
    """Return the verified multilingual encoder for Arabic-script queries.

    None when its files or the ONNX runtime are missing, so ranking stays on the
    default encoder. A failed check is remembered until the files change, so a
    broken install is not re-hashed on every query and a later install is seen.
    """
    folder = directory().resolve()
    stamp = _stamp(folder)
    if stamp is None:
        return None
    key = (folder, stamp)
    with LOCK:
        if key not in _MULTI:
            _MULTI.clear()
            try:
                from .portable import Encoder

                _MULTI[key] = Encoder("multi")
            except (ImportError, RuntimeError, ValueError, OSError):
                _MULTI[key] = None
        return _MULTI[key]


multilingual.cache_clear = _MULTI.clear  # type: ignore[attr-defined]
