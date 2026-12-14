import pytest

from splicairn import Engine


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLICAIRN_HOME", str(tmp_path / "private"))
    root = tmp_path / "workspace"
    root.mkdir()
    return root


@pytest.fixture
def engine(isolate):
    return Engine(isolate, "first", None)
