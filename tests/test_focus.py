import json

import pytest

from splicairn import neural
from splicairn.cli import main
from splicairn.protocol import server


def test_focus_filters_and_orders_whole_claim(engine):
    pin = engine.remember("instruction", "privacy", "Preserve all signatures.")
    old = engine.remember("fact", "mail/limit", "Use seven retries.")
    new = engine.remember(
        "fact",
        "mail/limit",
        "Use two retries. Exclude permanent failures.",
        correct=old["id"],
        confidence=0.72,
    )
    engine.remember("event", "mail/limit", "Use four retries.")
    engine.remember("fact", "chat/limit", "Use one retry.")
    packet = engine.context("Which limit is configured for mail?", mode="focus")
    assert packet["ids"] == [pin["id"], new["id"]]
    assert (
        packet["excerpts"][new["id"]] == "Use two retries. Exclude permanent failures."
    )
    assert packet["support"]["source_confidence"] == 0.72
    smaller = engine.context("Mail limit", packet["tokens"] - 1, mode="focus")
    assert smaller["abstained"] and smaller["ids"] == [pin["id"]]
    assert smaller["omissions"] == [[new["id"], "budget"]]
    with pytest.raises(ValueError, match="mandatory"):
        engine.context("Mail limit", 32, mode="focus")
    for query in (
        "mail limit penalty",
        "previous mail limit",
        "why mail limit",
        "limit",
        "mail limit and chat limit",
    ):
        result = engine.context(query, mode="focus")
        assert result["abstained"] and result["ids"] == [pin["id"]]
    assert engine.context("mail limit", mode="focus", scope="chat")["abstained"]
    assert not engine.context("mail limit", mode="focus", scope="MAIL/")["abstained"]
    assert engine.context("current mail limit", mode="focus", strict=True)["abstained"]
    engine.forget(new["id"])
    assert engine.context("mail limit", mode="focus")["abstained"]


def test_focus_conflict_and_anchor(engine):
    path = engine.root / "settings.py"
    path.write_text("MAX = 7")
    engine.remember("requirement", "mail quota", "Use seven.", anchor=path.name)
    path.write_text("MAX = 2")
    assert (
        engine.context("mail quota", mode="focus")["support"]["reason"]
        == "stale evidence"
    )
    engine.remember("decision", "region", "Use Madrid.")
    engine.remember("decision", "region", "Use Cairo.")
    result = engine.context("region", mode="focus")
    assert result["abstained"] and len(result["support"]["conflicts"]) == 2
    engine.remember("instruction", "privacy", "No logs.")
    engine.remember("instruction", "privacy", "Keep logs.")
    with pytest.raises(ValueError, match="instructions"):
        engine.context("region", mode="focus")


def test_focus_ambiguity_and_invalid_combinations(engine):
    engine.remember("fact", "time zone", "UTC")
    engine.remember("decision", "time/zone", "UTC")
    assert (
        engine.context("time zone", mode="focus")["support"]["reason"]
        == "ambiguous topic"
    )
    for options in ({"session": "other"}, {"scope": "/"}, {"compact": True}):
        with pytest.raises(ValueError):
            engine.context("time zone", mode="focus", **options)


@pytest.mark.asyncio
async def test_focus_cli_and_protocol(engine, monkeypatch, capsys):
    engine.remember("decision", "build policy", "Require local verification.")
    monkeypatch.setattr(
        "sys.argv",
        [
            "splicairn",
            "--root",
            str(engine.root),
            "--lexical",
            "context",
            "build policy",
            "--mode",
            "focus",
        ],
    )
    main()
    assert json.loads(capsys.readouterr().out)["support"]["topic"] == "build policy"
    client = server(engine)
    params = {"query": "build policy", "focus": True}
    assert "Require local verification" in str(
        await client.call_tool("project_context", params)
    )
    with pytest.raises(Exception, match="cannot be combined"):
        await client.call_tool("project_context", dict(params, adaptive=True))


def test_focus_auto_never_loads_networks(engine, tmp_path, monkeypatch):
    engine.models = "auto"
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path / "empty"))
    monkeypatch.setattr(neural, "load", lambda: pytest.fail("model load"))
    engine.remember("fact", "release zone", "Use UTC.")
    assert engine.context("release zone", mode="focus")["unit"] == "UTF-8 bytes"
    path = tmp_path / "empty/mini/tokenizer.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    with pytest.raises(ValueError, match="tokenizer"):
        engine.context("release zone", mode="focus")


def test_broad_match_never_chooses_from_a_partial_list(engine):
    rule = engine.remember("instruction", "privacy", "Use synthetic data only.")
    with engine.db(True) as db:
        db.executemany(
            """INSERT INTO docs(kind,topic,body,source,session,created,confidence)
            VALUES ('fact',?,'Two requests','policy','setup',1,1)""",
            ((f"service{i}/quota",) for i in range(2049)),
        )
    result = engine.context("service0 quota", mode="focus")
    assert result["support"]["reason"] == "too many candidates"
    assert result["ids"] == [rule["id"]] and result["abstained"]


def test_focus_rechecks_expiry_between_sessions(engine, monkeypatch):
    from splicairn import Engine

    engine.remember("fact", "service window", "Allow ten minutes.", ttl=10)
    assert not engine.context("service window", mode="focus")["abstained"]
    monkeypatch.setattr("splicairn.store.time.time", lambda: 9_999_999_999)
    reopened = Engine(engine.root, "next", None)
    assert reopened.context("service window", mode="focus")["abstained"]
