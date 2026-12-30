# SPDX-License-Identifier: MIT
"""scripts/fetch_references.py saves a live page only when the server answers 200."""

from __future__ import annotations

import shutil
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import fetch_references
import pytest


@pytest.mark.skipif(shutil.which("curl") is None, reason="the script fetches with curl")
@pytest.mark.parametrize(("status", "kept"), [(200, True), (202, False), (503, False)])
def test_only_a_200_is_saved(status, kept, tmp_path, monkeypatch):
    class Page(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(b"a page")

        def log_message(self, *arguments):
            pass

    monkeypatch.setenv("no_proxy", "127.0.0.1")
    with HTTPServer(("127.0.0.1", 0), Page) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        entry = {"path": "reference/page.html", "url": url, "sha256": "", "live": True}
        monkeypatch.setattr(fetch_references, "FILES", [entry])
        monkeypatch.setattr(fetch_references, "ROOT", tmp_path)
        assert fetch_references.fetch_files(verify=False) == (0 if kept else 1)
        server.shutdown()
    assert (tmp_path / "reference/page.html").exists() is kept
