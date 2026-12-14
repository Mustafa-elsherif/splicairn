import json
import os
import threading
from http.client import HTTPConnection

import pytest

from splicairn import neural
from splicairn.browser import create


def test_local_inspector(engine, monkeypatch):
    engine.remember("decision", "worker", "Flush the queue")
    srv, url = create(engine, 0)
    origin, key = url.split("/#")
    worker = threading.Thread(target=srv.serve_forever, daemon=True)
    worker.start()

    def request(body, token=key):
        c = HTTPConnection(srv.host, timeout=5)
        try:
            c.request(
                "POST",
                "/api",
                json.dumps(body),
                {"X-Workspace": token, "Origin": origin},
            )
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    try:
        assert request({"action": "load"}, "bad")[0] == 403
        for route, status in [("/", 200), ("/unknown", 404), ("/app.js", 200)]:
            client = HTTPConnection(srv.host, timeout=5)
            client.request("GET", route)
            response = client.getresponse()
            assert response.status == status
            if status == 200:
                assert (
                    "frame-ancestors 'none'"
                    in response.headers["Content-Security-Policy"]
                )
                assert key.encode() not in response.read()
            client.close()
        assert request([])[0] == 400
        assert request({"action": "search", "budget": True})[0] == 400
        assert request({"action": "load", "payload": "a" * 8192})[0] == 400
        data = json.loads(request({"action": "load"})[1])
        assert data["rows"][0]["topic"] == "worker"
        search = {"action": "search", "q": "queue", "budget": 512}
        assert "Flush" in json.loads(request(search)[1])["context"]["text"]

        assert request({**search, "mode": "bad"})[0] == 400
        assert request({**search, "strict": "true"})[0] == 400
        assert request({**search, "mode": "adaptive", "strict": True})[0] == 200

        def failure(*args, **kwargs):
            raise RuntimeError("hidden workspace details")

        monkeypatch.setattr(engine, "search", failure)
        code, body = request(search)
        assert code == 500 and b"hidden" not in body
    finally:
        srv.shutdown()
        worker.join()
        srv.server_close()


def test_offline_diagnostics(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path))
    monkeypatch.setenv("SPLICAIRN_PROFILE", "invalid")
    with pytest.raises(ValueError):
        neural.configuration()
    monkeypatch.setenv("SPLICAIRN_PROFILE", "code")
    with pytest.raises(ValueError):
        neural.load()
    from splicairn.portable import Encoder

    with pytest.raises((ValueError, RuntimeError), match="Install"):
        Encoder("code")
    monkeypatch.setattr(neural, "find_spec", lambda name: None)
    assert not neural.diagnostics()["ready"]


@pytest.mark.skipif(
    not os.getenv("SPLICAIRN_TEST_PROFILES"), reason="requires local ONNX weights"
)
@pytest.mark.parametrize("name", ["code", "int8", "multi"])
def test_profile_runtime(name):
    import numpy as np

    from splicairn.portable import Encoder

    encoder = Encoder(name)
    vectors = encoder.run(
        ["queue configuration", "queue configuration", "فترة الانتظار"]
    )
    assert vectors.shape[0] == 3 and np.allclose(vectors[0], vectors[1])
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1)
    assert not np.allclose(vectors[0], vectors[2])
