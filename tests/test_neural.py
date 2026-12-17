import os

import pytest

from splicairn.neural import Models, focus_counter


@pytest.mark.skipif(
    not os.getenv("SPLICAIRN_TEST_MODELS"), reason="requires verified weights"
)
def test_real_models(engine):
    engine.models = Models(device=os.getenv("SPLICAIRN_DEVICE", "cpu"))
    engine.remember(
        "fact", "transport", "The car uses electricity from a rechargeable battery."
    )
    engine.remember("fact", "fruit", "Citrus groves produce oranges.")
    counter = focus_counter()
    assert counter is not None
    for text in ["word", "retry limit " * 180, "Café 東京 موعد"]:
        assert counter.tokens(text) == engine.models.tokens(text)
    r = engine.search("How is the automobile powered?")
    assert r[0]["topic"] == "transport" and r[0]["trace"]["logit"] is not None
    assert engine.context("battery", 64)["tokens"] <= 64
    with engine.db() as db:
        assert db.execute("SELECT count(*) FROM vectors").fetchone()[0] == 2
