from ghostcheck.server import Handler


class handler(Handler):
    def do_GET(self):
        self.send_json(200, {"status": "ok"})
