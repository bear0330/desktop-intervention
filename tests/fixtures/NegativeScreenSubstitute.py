# SPDX-License-Identifier: BSD-3-Clause
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


PORT = 8990


class NegativeScreenHandler(BaseHTTPRequestHandler):
    def _writeResponse(self, body):
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._writeResponse(b"NegativeScreen test.\r\n")

    def do_POST(self):
        command = self.rfile.read(int(self.headers["Content-Length"])).decode()
        with Path("commands.txt").open("a", encoding="utf-8") as output:
            output.write(command + "\n")

        self._writeResponse(b"Ok.\r\n")


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", PORT), NegativeScreenHandler) as server:
        server.serve_forever()
