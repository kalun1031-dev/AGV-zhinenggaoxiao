"""极简代理: Windows 8080 -> Jetson 9090，解决Flask SSH超时问题"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request, json

NANO = "http://192.168.137.2:9090"


class Proxy(BaseHTTPRequestHandler):
    def _respond(self, data):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b"{}"

        # 路由映射
        path = self.path
        if path == "/api/chassis/move":
            try:
                d = json.loads(body)
                body = json.dumps(
                    {
                        "x": int(d.get("x", 0)),
                        "y": int(d.get("y", 0)),
                        "time": int(d.get("time", 500)),
                    }
                ).encode()
            except Exception:
                pass
            path = "/api/chassis/rel"

        try:
            req = urllib.request.Request(NANO + path, data=body, method="POST")
            req.add_header("Content-Type", "application/json")
            r = urllib.request.urlopen(req, timeout=8)
            self._respond(r.read())
        except Exception as e:
            self._respond(json.dumps({"ok": False, "error": str(e)}).encode())

    def do_GET(self):
        try:
            r = urllib.request.urlopen(NANO + self.path, timeout=8)
            self._respond(r.read())
        except Exception as e:
            self.send_response(503)
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Proxy: 8080 -> %s" % NANO)
    HTTPServer(("0.0.0.0", 8080), Proxy).serve_forever()
