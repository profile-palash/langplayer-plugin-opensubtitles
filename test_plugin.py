"""Tests for the OpenSubtitles add-on.

A local fake OpenSubtitles server stands in for the real API (the
add-on's hidden ``baseUrl`` setting points at it), so the tests need
no network and no real API key.
"""

import gzip
import json
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent

SEARCH_BODY = {
    "data": [
        {
            "attributes": {
                "language": "en",
                "download_count": 1234,
                "from_trusted": True,
                "hearing_impaired": False,
                "hd": True,
                "release": "Movie.2020.1080p",
                "files": [{"file_id": 42, "file_name": "Movie 2020.srt"}],
            }
        },
        {"attributes": {"files": []}},
        {"attributes": {"files": [{"file_id": 0, "file_name": "bad.srt"}]}},
    ]
}
SRT = "1\n00:00:01,000 --> 00:00:02,500\nHello there\n"


class FakeOpenSubtitles(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def _json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        FakeOpenSubtitles.seen.append(
            (self.path, self.headers.get("Api-Key"), self.headers.get("User-Agent"))
        )
        if self.path.startswith("/api/v1/subtitles"):
            if "quota" in self.path:
                self._json(429, {"message": "too many"})
            elif "badkey" in self.path:
                self._json(403, {"message": "invalid api key"})
            else:
                self._json(200, SEARCH_BODY)
        elif self.path == "/files/movie.srt.gz":
            data = gzip.compress(SRT.encode())
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif self.path == "/api/v1/download" and body.get("file_id") == 43:
            self._json(
                406,
                {
                    "message": "You have downloaded your allowed 20 subtitles for 24h",
                    "remaining": 0,
                    "requests": 20,
                    "reset_time_utc": "2026-12-31T23:59:59.999Z",
                },
            )
        else:
            self._json(404, {"message": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeOpenSubtitles.seen.append((self.path, body))
        if self.path == "/api/v1/download" and body.get("file_id") == 42:
            port = self.server.server_address[1]
            self._json(
                200,
                {
                    "link": f"http://127.0.0.1:{port}/files/movie.srt.gz",
                    "file_name": "Movie 2020.srt",
                    "requests": 3,
                    "remaining": 17,
                    "reset_time_utc": "2026-12-31T23:59:59.999Z",
                },
            )
        elif self.path == "/api/v1/download" and body.get("file_id") == 43:
            self._json(
                406,
                {
                    "message": "You have downloaded your allowed 20 subtitles for 24h",
                    "remaining": 0,
                    "requests": 20,
                    "reset_time_utc": "2026-12-31T23:59:59.999Z",
                },
            )
        else:
            self._json(404, {"message": "not found"})


class OpenSubtitlesPluginTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenSubtitles)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def run_plugin(self, request):
        request = dict(request)
        settings = dict(request.get("settings") or {})
        settings.setdefault("baseUrl", self.base)
        request["settings"] = settings
        done = subprocess.run(
            [sys.executable, str(ROOT / "main.py")],
            input=json.dumps(request),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_setup(self):
        self.assertEqual(self.run_plugin({"action": "setup"}), {"ok": True})

    def test_search_results(self):
        reply = self.run_plugin(
            {"action": "search", "query": "Movie 2020", "language": "en"}
        )
        self.assertTrue(reply["ok"])
        self.assertEqual(len(reply["results"]), 1)
        row = reply["results"][0]
        self.assertEqual(row["id"], "42")
        self.assertEqual(row["name"], "Movie 2020.srt")
        self.assertEqual(row["downloads"], 1234)
        self.assertTrue(row["trusted"])
        self.assertTrue(row["hd"])
        # Sorted, lower-cased query parameters, app key header sent.
        path, key, agent = FakeOpenSubtitles.seen[-1]
        self.assertIn("languages=en", path)
        self.assertIn("query=movie+2020", path)
        self.assertTrue(key)
        self.assertIn("LangPlayer", agent)

    def test_stored_own_api_key_is_ignored(self):
        self.run_plugin(
            {
                "action": "search",
                "query": "Movie",
                "language": "en",
                "settings": {"apiKey": "my-own-key"},
            }
        )
        sent_key = FakeOpenSubtitles.seen[-1][1]
        self.assertTrue(sent_key)
        self.assertNotEqual(sent_key, "my-own-key")

    def test_quota_and_bad_key_are_plain(self):
        reply = self.run_plugin({"action": "search", "query": "quota", "language": "en"})
        self.assertFalse(reply["ok"])
        self.assertIn("limit", reply["message"].lower())
        reply = self.run_plugin({"action": "search", "query": "badkey", "language": "en"})
        self.assertFalse(reply["ok"])
        self.assertIn("refused", reply["message"].lower())

    def test_empty_query(self):
        reply = self.run_plugin({"action": "search", "query": "  ", "language": "en"})
        self.assertFalse(reply["ok"])
        self.assertIn("title", reply["message"].lower())

    def test_download_gzip_subtitle(self):
        reply = self.run_plugin(
            {"action": "download", "id": "42", "name": "Movie 2020.srt"}
        )
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["name"], "Movie 2020.srt")
        self.assertIn("Hello there", reply["text"])

    def test_download_reports_remaining_quota(self):
        reply = self.run_plugin({"action": "download", "id": "42", "name": "Movie 2020.srt"})
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["quota"]["remaining"], 17)
        self.assertEqual(reply["quota"]["used"], 3)
        self.assertIn("2026-12-31", reply["quota"]["resetTimeUtc"])

    def test_quota_refusal_is_plain_and_carries_counter(self):
        reply = self.run_plugin({"action": "download", "id": "43", "name": "Movie 2020.srt"})
        self.assertFalse(reply["ok"])
        self.assertIn("daily download limit", reply["message"].lower())
        self.assertIn("0 downloads left", reply["message"])
        self.assertIn("searching still works", reply["message"].lower())
        self.assertEqual(reply["quota"]["remaining"], 0)

    def test_connection_uses_no_download(self):
        reply = self.run_plugin({"action": "test"})
        self.assertTrue(reply["ok"])
        self.assertIn("Connected", reply["message"])
        self.assertNotIn("quota", reply)

    def test_download_bad_id(self):
        reply = self.run_plugin({"action": "download", "id": "nope", "name": "x.srt"})
        self.assertFalse(reply["ok"])
        self.assertIn("search again", reply["message"].lower())

    def test_unknown_action(self):
        reply = self.run_plugin({"action": "explode"})
        self.assertFalse(reply["ok"])

    def test_manifest(self):
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["type"], "subtitle-search")
        self.assertEqual(manifest["hosts"], [])
        self.assertEqual(manifest["settings"], [])


if __name__ == "__main__":
    unittest.main()
