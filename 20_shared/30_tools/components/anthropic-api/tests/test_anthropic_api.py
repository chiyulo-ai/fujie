"""test_anthropic_api
用途：anthropic_api 零件的回歸測試；127.0.0.1 假伺服器、假金鑰，不碰真網路。
用法：python -m pytest -p no:cacheprovider 20_shared/30_tools/components/anthropic-api/tests
結束碼：0 全過｜1 有失敗
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import anthropic_api as AA  # noqa: E402

KEY = "fake-key-component-0074"


@pytest.fixture()
def srv():
    st = {"status": 200, "h": None, "n": 0}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            st["n"] += 1
            st["h"] = {k.lower(): v for k, v in self.headers.items()}
            self.rfile.read(int(self.headers["Content-Length"]))
            data = (b'{"ok": 1}' if st["status"] == 200 else ("err " + KEY).encode())
            self.send_response(st["status"])
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    s = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    st["url"] = f"http://127.0.0.1:{s.server_address[1]}/v1/messages"
    yield st
    s.shutdown()
    s.server_close()


def test_cost():
    assert AA.cost(1_000_000, 0, 4, 20) == 4.0
    assert AA.cost(500_000, 16_000, 4, 20, 0.5) == pytest.approx(1.16)


def test_headers_styles():
    assert AA.headers(KEY, "v")["x-api-key"] == KEY and "Authorization" not in AA.headers(KEY, "v")
    assert AA.headers(KEY, "v", "bearer")["Authorization"] == "Bearer " + KEY


def test_read_key_strips_bom(tmp_path):
    p = tmp_path / "k.txt"
    p.write_bytes(b"\xef\xbb\xbf" + KEY.encode() + b"\r\n")
    assert AA.read_key(p) == KEY


def test_request_ok(srv):
    assert AA.request("POST", srv["url"], KEY, "2026-10-21", {"a": 1}, 10) == {"ok": 1}
    assert srv["h"]["x-api-key"] == KEY and srv["h"]["anthropic-version"] == "2026-10-21"


def test_error_scrubbed_and_no_retry(srv):
    srv["status"] = 500
    with pytest.raises(AA.ApiError) as e:
        AA.request("POST", srv["url"], KEY, "v", {"a": 1}, 10)
    assert KEY not in str(e.value) and "***" in str(e.value) and srv["n"] == 1


def test_unreachable():
    with pytest.raises(AA.ApiError):
        AA.request("POST", "http://127.0.0.1:9/x", KEY, "v", {}, 2)
