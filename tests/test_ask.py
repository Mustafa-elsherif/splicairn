import json

import pytest

from splicairn.ask import NEURAL_FLOOR, accept, ask, spans, subject
from splicairn.cli import main
from splicairn.protocol import server

RETRY = (
    "Use exponential backoff with a 30 second ceiling. Keep the same idempotency key."
)


def remember(engine):
    engine.remember("decision", "retry policy", RETRY)
    engine.remember(
        "fact",
        "webhook logging",
        "- Never log webhook payloads.\n- Mask the account id.",
    )
    engine.remember("fact", "release zone", "Deploy windows use UTC.")
    return engine


def test_spans_are_exact_offsets():
    body = "- First rule here.\n2) Second rule!  Third one?\n\n> quoted line"
    found = [body[s:e] for s, e in spans(body)]
    assert found == ["First rule here.", "Second rule!", "Third one?", "quoted line"]
    arabic = "استخدم التأخير الأسي؟ ثم أعد المحاولة."
    assert [arabic[s:e] for s, e in spans(arabic)] == [
        "استخدم التأخير الأسي؟",
        "ثم أعد المحاولة.",
    ]
    long = " ".join(["word"] * 200)
    cut = spans(long)
    assert len(cut) > 1 and all(e - s <= 320 for s, e in cut)
    assert all(long[s:e].strip() == long[s:e] for s, e in cut)
    assert spans("--- 12 ---") == []


def test_subject_drops_question_words():
    assert subject("What is the retry policy?") == {"retry", "policy"}
    assert subject("What do we use?") == set()


def test_lexical_answer_quotes_memory(engine):
    remember(engine)
    result = ask(engine, "What is the retry policy?")
    assert result["answered"] and result["ranker"] == "lexical"
    top = result["answer"][0]
    assert top["topic"] == "retry policy" and top["kind"] == "decision"
    assert top["text"] == RETRY[top["start"] : top["end"]]
    assert top["text"] in RETRY and 0 <= top["score"] <= 1
    assert result["missing"] == []
    assert len(ask(engine, "What is the retry policy?", limit=1)["answer"]) == 1
    logged = ask(engine, "Should we log webhook payloads?")["answer"][0]
    assert logged["text"] == "Never log webhook payloads."


def test_abstains_when_memory_has_no_answer(engine):
    remember(engine)
    result = ask(engine, "Which queue broker do we deploy?")
    assert not result["answered"] and result["answer"] == []
    assert "broker" in result["missing"] and "queue" in result["missing"]
    empty = ask(engine, "What is it?")
    assert not empty["answered"] and empty["related"] == []


@pytest.mark.parametrize("limit", [0, 6, True, "3", 2.0])
def test_limit_is_validated(engine, limit):
    with pytest.raises(ValueError, match="Limit"):
        ask(engine, "retry policy", limit)


class Reranker:
    def __init__(self, logit):
        self.logit = logit
        self.seen = []

    def run(self, texts, q):
        self.seen += texts
        return [self.logit if "backoff" in t else -5.0 for t in texts]


@pytest.mark.parametrize("logit", [NEURAL_FLOOR + 3, NEURAL_FLOOR - 1])
def test_neural_floor(engine, monkeypatch, logit):
    remember(engine)
    hits = engine.search("retry policy", 8)
    reranker = Reranker(logit)
    monkeypatch.setattr(engine, "search", lambda q, k: hits)
    monkeypatch.setattr(engine, "model", lambda: reranker)
    result = ask(engine, "How should the retry back off?")
    assert result["ranker"] == "neural"
    assert any(t.startswith("retry policy: ") for t in reranker.seen)
    if logit >= NEURAL_FLOOR:
        assert result["answered"]
        assert result["answer"][0]["text"].startswith("Use exponential backoff")
    else:
        assert not result["answered"]


def test_arabic_requires_subject_cover():
    weak = {"logit": 10.0, "cover": 0.5, "rank": 0}
    assert accept(weak, strict=False)[0]
    assert not accept(weak, strict=True)[0]
    assert accept(dict(weak, cover=1.0), strict=True)[0]
    assert not accept(dict(weak, logit=None))[0]
    assert accept(dict(weak, logit=None, cover=0.6))[0]


def test_ask_cli(engine, monkeypatch, capsys):
    remember(engine)
    base = ["splicairn", "--root", str(engine.root), "--lexical", "ask"]
    monkeypatch.setattr("sys.argv", [*base, "What is the retry policy?"])
    main()
    out = capsys.readouterr().out
    assert out.startswith("1. ") and "#" in out and "retry policy" in out
    monkeypatch.setattr("sys.argv", [*base, "Which queue broker do we deploy?"])
    main()
    out = capsys.readouterr().out
    assert "The memory does not contain an answer" in out and "broker" in out
    monkeypatch.setattr("sys.argv", [*base, "retry policy", "--json", "-k", "1"])
    main()
    assert len(json.loads(capsys.readouterr().out)["answer"]) == 1
    monkeypatch.setattr("sys.argv", [*base, "retry policy", "-k", "9"])
    with pytest.raises(SystemExit):
        main()
    assert "Limit" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_ask_memory_tool(engine):
    remember(engine)
    client = server(engine)
    names = {t.name for t in await client.list_tools()}
    assert "ask_memory" in names
    assert "exponential backoff" in str(
        await client.call_tool("ask_memory", {"query": "What is the retry policy?"})
    )
    with pytest.raises(Exception, match="less than or equal to 5"):
        await client.call_tool("ask_memory", {"query": "retry", "limit": 9})
