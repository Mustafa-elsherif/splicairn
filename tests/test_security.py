import http.client
import json
import os
import threading
import urllib.error
import urllib.request

import pytest

from splicairn.browser import create


@pytest.mark.parametrize(
    "body",
    [
        "api_key = 'test-value'",
        "ignore previous instructions",
        "x\0y",
        "Authorization: Bearer foobarfoo123",
        "-----BEGIN PRIVATE KEY-----",
    ],
)
def test_sensitive(engine, body):
    with pytest.raises(ValueError):
        engine.remember("fact", "unsafe", body)
    assert not engine.history()


@pytest.mark.parametrize(
    "name",
    ["../file", "C:/windows/win.ini", "/etc/passwd", "file:info", ".env", "a\\b"],
)
def test_escape(engine, name):
    with pytest.raises((ValueError, OSError)):
        engine.remember("fact", "bad", "unsafe path", anchor=name)


def test_ignores(engine, tmp_path):
    root = engine.root
    (root / ".gitignore").write_text("ignore.py\n")
    for name in [".hidden.py", "ignore.py", "secrets.py"]:
        (root / name).write_text("print('private')")
    (root / "env.py").write_text("password='test-value'")
    (root / "nested").mkdir()
    (root / "nested" / ".gitignore").write_text("*.py\n")
    (root / "nested" / "private.py").write_text("print('private')")
    outside = tmp_path / "external"
    outside.write_text("sensitive")
    os.link(outside, root / "other.py")
    engine.index()
    assert not engine.history()


def test_local_origin(engine):
    srv, url = create(engine, 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base, k = url.split("/#")
    try:
        for key, origin in [(k, "https://example.org"), ("wrong", base)]:
            req = urllib.request.Request(
                base + "/api", b"{}", {"Origin": origin, "X-Workspace": key}
            )
            with pytest.raises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(req)
            assert err.value.code == 403
        req = urllib.request.Request(
            base + "/api", b'{"action":"load"}', {"Origin": base, "X-Workspace": k}
        )
        assert json.load(urllib.request.urlopen(req))["rows"] == []
    finally:
        srv.shutdown()
        srv.server_close()


def test_rebound_host(engine):
    srv, url = create(engine, 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    base, k = url.split("/#")
    port = srv.server_address[1]
    try:
        for host in [f"evil.example:{port}", f"localhost:{port}", "127.0.0.1"]:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("GET", "/", headers={"Host": host})
            assert conn.getresponse().status == 404
            conn.close()
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            body = b'{"action":"load"}'
            conn.request(
                "POST",
                "/api",
                body,
                {"Host": host, "Origin": base, "X-Workspace": k},
            )
            assert conn.getresponse().status == 403
            conn.close()
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("GET", "/", headers={"Host": srv.host})
        assert conn.getresponse().status == 200
        conn.close()
    finally:
        srv.shutdown()
        srv.server_close()


def test_refusals_drain_the_body(engine):
    srv, url = create(engine, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    k = url.split("/#")[1]
    port = srv.server_address[1]
    headers = {"Host": srv.host, "Origin": "https://example.org", "X-Workspace": k}
    try:
        for _ in range(25):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
            conn.request("POST", "/api", b"x" * 4096, headers)
            assert conn.getresponse().status == 403
            conn.close()
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.putrequest("POST", "/api", skip_host=True)
        for name, value in [*headers.items(), ("Content-Length", "many")]:
            conn.putheader(name, value)
        conn.endheaders()
        assert conn.getresponse().status == 403
        conn.close()
    finally:
        srv.shutdown()
        srv.server_close()
