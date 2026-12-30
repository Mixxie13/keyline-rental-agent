import argparse
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agent


class Handler(BaseHTTPRequestHandler):
    def reply(self, data, status=200, mime="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply(
                Path(__file__).with_name("index.html").read_bytes(),
                mime="text/html; charset=utf-8",
            )
        elif self.path == "/api":
            self.reply(agent.snapshot())
        else:
            self.reply({}, 404)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if (
                self.headers.get("Content-Type") != "application/json"
                or not 0 < n <= 1024
            ):
                raise ValueError
            data = json.loads(self.rfile.read(n))
            if self.path == "/run":
                rid = agent.run(data["case"])
            elif self.path == "/review":
                rid = data["id"]
                agent.decide(rid, data["decision"])
            else:
                raise ValueError
            self.reply({"id": rid})
        except (ValueError, TypeError, KeyError):
            self.reply({}, 400)
        except Exception:
            self.reply({}, 500)


def main():
    parser = argparse.ArgumentParser(description="Run Keyline locally")
    parser.add_argument("--fresh", action="store_true", help="Use a temporary demo database")
    parser.add_argument("--local", action="store_true", help="Use llama-server on port 8081")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.local:
        agent.MODE = "local"
        agent.MODEL = os.getenv("AGENT_MODEL", "qwen3")
    with tempfile.TemporaryDirectory() as folder:
        if args.fresh:
            agent.DB = str(Path(folder) / "demo.sqlite3")
        agent.initialize()
        with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
            print(f"Keyline · {agent.MODE} · http://127.0.0.1:{args.port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
