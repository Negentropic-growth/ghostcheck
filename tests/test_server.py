import http.client
import importlib.util
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("ghostcheck.server"), "HTTP service must exist")
        from ghostcheck.server import make_server

        server = self.start_server(make_server("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{server.server_port}"

    def start_server(self, server):
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        return server

    def test_example_serves_an_actual_audit_report(self):
        with urllib.request.urlopen(self.url + "/api/example", timeout=3) as result:
            report = json.load(result)
        self.assertTrue(report["example"])
        self.assertEqual(report["counts"], {"checked": 8, "issues": 3, "warnings": 2, "healthy": 3})
        self.assertIn(404, {row["code"] for row in report["checks"]})

    def test_user_url_cannot_target_the_server_itself(self):
        request = urllib.request.Request(
            self.url + "/api/audit",
            data=json.dumps({"url": "http://127.0.0.1/"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as failure:
            urllib.request.urlopen(request, timeout=3)
        with failure.exception as response:
            self.assertEqual(response.code, 400)
            self.assertIn("public", json.load(response)["error"])

    def test_audit_reads_html_and_observes_a_broken_link(self):
        class TestSite(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(b'<title>Test shop</title><a href="/gone">Gone</a>')

            def do_HEAD(self):
                self.send_response(404)
                self.end_headers()

        site = self.start_server(ThreadingHTTPServer(("127.0.0.1", 0), TestSite))
        request = urllib.request.Request(
            self.url + "/api/audit",
            data=json.dumps({"url": "https://test.example/"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with patch("ghostcheck.network.connect", side_effect=lambda *args: http.client.HTTPConnection("127.0.0.1", site.server_port)):
            with urllib.request.urlopen(request, timeout=3) as response:
                report = json.load(response)

        self.assertFalse(report["example"])
        self.assertEqual(report["title"], "Test shop")
        self.assertEqual(report["checks"][1]["url"], "https://test.example/gone")
        self.assertEqual(report["checks"][1]["code"], 404)
        self.assertEqual(report["counts"], {"checked": 2, "issues": 1, "warnings": 0, "healthy": 1})
