import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api import audit, example, health


class DeploymentTests(unittest.TestCase):
    def request(self, handler, path, data=None):
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                request = Request(
                    f"http://127.0.0.1:{server.server_port}{path}",
                    data=data,
                    headers={"Content-Type": "application/json"},
                )
                with urlopen(request, timeout=3) as response:
                    return json.load(response)
            finally:
                server.shutdown()
                worker.join()

    def test_example_and_health_routes(self):
        self.assertTrue(self.request(example.handler, "/api/example")["example"])
        self.assertEqual(self.request(health.handler, "/api/health"), {"status": "ok"})
        self.assertEqual(self.request(health.handler, "/health"), {"status": "ok"})

    def test_audit_adapter_keeps_input_validation(self):
        with self.assertRaises(HTTPError) as failure:
            self.request(audit.handler, "/api/audit", b"{}")
        with failure.exception as response:
            self.assertEqual(response.code, 400)
            self.assertEqual(json.load(response)["error"], "Enter a webpage URL.")
