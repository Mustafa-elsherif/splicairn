import json

import pytest

from splicairn.neural import Models
from splicairn.workflow import resume


def test_no_late_ambiguous_policy(engine, monkeypatch):
    original = engine.context

    def change_policy(*args):
        packet = original(*args)
        engine.remember("instruction", "logs", "Retain records.")
        engine.remember("instruction", "logs", "Purge records.")
        return packet

    monkeypatch.setattr(engine, "context", change_policy)
    with pytest.raises(ValueError, match="conflicting"):
        resume(engine, "records")
    assert (
        json.loads((engine.home / "last-run.json").read_text())[-1]["stage"]
        == "blocked"
    )


def test_invalid_transfer_is_atomic(engine, tmp_path):
    path = tmp_path / "invalid.json"
    engine.remember("event", "change", "Reopened migration")
    engine.export(path)
    data = json.loads(path.read_text())
    data["records"] *= 2
    for invalid in [None, data, {"format": 1, "records": [None]}]:
        path.write_text(json.dumps(invalid))
        with pytest.raises(ValueError):
            engine.transfer(path, trusted=True)
    assert len(engine.history()) == 1


def test_low_memory_switches_both_models():
    import torch

    model = Models.__new__(Models)
    model.embed = torch.nn.Linear(3, 1)
    model.cross = torch.nn.Linear(3, 1)
    model.device = "cuda"
    model.t = torch
    model.batch = 32

    def exhausted(*args, **kwargs):
        if model.device == "cuda":
            raise torch.cuda.OutOfMemoryError()
        raise StopIteration()

    model.embed_tok = exhausted
    with pytest.raises(StopIteration):
        model.run(["workspace"])
    assert model.device == "cpu" and model.batch == 8
    assert all(net.weight.device.type == "cpu" for net in (model.embed, model.cross))


def test_resume_recovers_an_edited_symbol(engine):
    file = engine.root / "worker.py"
    file.write_text("def old_name(): pass")
    engine.index()
    file.write_text("def reconcile_invoice(): pass")
    assert engine.context("invoice")["abstained"]
    assert "reconcile_invoice" in resume(engine, "invoice")["context"]["text"]
