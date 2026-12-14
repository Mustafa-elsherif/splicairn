import pytest


@pytest.mark.parametrize(
    ("name", "text"),
    [
        ("logic.py", "def reconcile():\n    return 42"),
        ("logic.js", "export function reconcile(){return 42}"),
        ("logic.ts", "export function reconcile():number{return 42}"),
        ("logic.go", "package logic\nfunc reconcile() int {return 42}"),
    ],
)
def test_incremental(engine, name, text):
    p = engine.root / name
    p.write_text(text)
    assert engine.index()["indexed"] == 1
    assert engine.index()["indexed"] == 0
    assert engine.search("reconcile")[0]["topic"] == "reconcile"
    a = engine.remember("decision", "ledger", "use reconciliation", anchor=name)["id"]
    assert any(a in edge[:2] for edge in engine.network()["edges"])
    p.write_text(text.replace("42", "41"))
    assert engine.evidence(a)["status"] == "stale" and not engine.search("reconcile")
    assert engine.index()["indexed"] == 1
    other = p.rename(p.with_name("renamed" + p.suffix))
    assert engine.index()["removed"] == 1 and engine.status()["files"] == 1
    other.unlink()
    assert engine.index()["removed"] == 1
    assert not engine.search("reconcile")


def test_dependency(engine):
    (engine.root / "one.py").write_text(
        "from two import helper\ndef foo():\n return helper()"
    )
    (engine.root / "two.py").write_text("def helper():\n return 10")
    engine.index()
    assert any(e[2] == "import candidate" for e in engine.network()["edges"])
    assert any(r["topic"] == "helper" for r in engine.search("foo"))


def test_rollback(engine, monkeypatch):
    (engine.root / "x.py").write_text("def abc():pass")
    engine.index()

    def broken(*args):
        raise RuntimeError("simulated interruption")

    monkeypatch.setattr("splicairn.store.scan", broken)
    with pytest.raises(RuntimeError):
        engine.index()
    assert engine.search("abc")
