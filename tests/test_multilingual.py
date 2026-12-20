import hashlib
import os
from pathlib import Path

import numpy as np
import pytest

from splicairn import Engine, neural


class Fake:
    def __init__(self, name):
        self.encoder = name
        self.cache_key = f"fake:{name}:v1"
        self.calls = 0
        self.ranked = 0

    def run(self, items, q=None):
        if q is not None:
            self.ranked += len(items)
            return np.array([len(set(q) & set(t)) for t in items], dtype=np.float32)
        self.calls += len(items)
        out = []
        for text in items:
            seed = int.from_bytes(
                hashlib.sha256((self.encoder + text).encode()).digest()[:8], "little"
            )
            v = np.random.default_rng(seed).standard_normal(16)
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32)


def records(engine):
    engine.remember("fact", "deploy", "Deploys run from the release branch on Fridays")
    engine.remember("fact", "storage", "Uploads are stored in the media bucket")
    engine.remember("fact", "النشر", "يتم النشر من فرع الإصدار كل يوم جمعة")


def test_arabic_queries_use_multilingual_encoder(engine):
    mini, multi = Fake("mini"), Fake("multi")
    mini.multilingual = multi
    engine.models = mini
    records(engine)
    hits = engine.search("متى يتم النشر؟")
    assert hits and {h["trace"]["backend"] for h in hits} == {"multi"}
    assert all(h["trace"]["logit"] is None for h in hits)
    assert multi.calls > 0 and mini.ranked == 0
    mixed = engine.search("أين يتم تخزين uploads؟")
    assert mixed[0]["trace"]["backend"] == "multi"


def test_english_queries_are_unchanged(engine):
    plain = Fake("mini")
    engine.models = plain
    records(engine)
    before = [(h["id"], h["score"]) for h in engine.search("when do deploys run")]
    routed, multi = Fake("mini"), Fake("multi")
    routed.multilingual = multi
    engine.models = routed
    after = [(h["id"], h["score"]) for h in engine.search("when do deploys run")]
    assert before == after and multi.calls == 0 and routed.ranked > 0


def test_arabic_falls_back_without_multilingual_encoder(engine):
    mini = Fake("mini")
    mini.multilingual = None
    engine.models = mini
    records(engine)
    hits = engine.search("متى يتم النشر؟")
    assert hits and hits[0]["trace"]["backend"] == "mini"
    assert mini.ranked > 0


def test_lexical_engine_ignores_arabic_routing(engine):
    records(engine)
    hits = engine.search("النشر")
    assert hits and hits[0]["trace"]["backend"] == "lexical"
    assert engine.multilingual() is None


def test_multilingual_loader_needs_verified_files(monkeypatch, tmp_path, isolate):
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path / "models"))
    neural.multilingual.cache_clear()
    assert neural.multilingual() is None
    folder = tmp_path / "models" / "multi"
    for name in neural.SPEC["multi"]["files"]:
        (folder / Path(name)).parent.mkdir(parents=True, exist_ok=True)
        (folder / Path(name)).write_bytes(b"not a model")
    assert neural.multilingual() is None
    assert neural.multilingual() is None
    assert Engine(isolate, "first", "auto").multilingual() is None
    neural.multilingual.cache_clear()


@pytest.mark.skipif(
    not os.environ.get("SPLICAIRN_TEST_PROFILES"),
    reason="set SPLICAIRN_TEST_PROFILES and SPLICAIRN_MODELS to run with real models",
)
def test_multilingual_encoder_ranks_arabic(monkeypatch, isolate):
    monkeypatch.setenv("SPLICAIRN_MODELS", os.environ["SPLICAIRN_MODELS"])
    neural.multilingual.cache_clear()
    engine = Engine(isolate, "first", "auto")
    records(engine)
    hits = engine.search("متى يتم النشر؟")
    assert hits[0]["trace"]["backend"] == "multi"
    assert "Fridays" in hits[0]["body"] or "جمعة" in hits[0]["body"]
    neural.multilingual.cache_clear()
