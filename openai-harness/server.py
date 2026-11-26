#!/usr/bin/env python3
"""Small browser harness for an OpenAI-compatible local model server."""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
UPSTREAM = os.environ.get("MLX_API_BASE_URL", "http://127.0.0.1:8089/v1").rstrip("/")
API_KEY = os.environ.get("MLX_API_KEY", "sk-local")
UPSTREAM_TIMEOUT = float(os.environ.get("MLX_API_TIMEOUT", "600"))


def upstream_request(path: str, method: str = "GET", payload: dict | None = None) -> tuple[int, bytes, str]:
    body = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"

    request = Request(f"{UPSTREAM}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=UPSTREAM_TIMEOUT) as response:
            return response.status, response.read(), response.headers.get_content_type()
    except HTTPError as error:
        return error.code, error.read(), error.headers.get_content_type()
    except URLError as error:
        message = json.dumps({"error": {"message": f"Cannot reach model server: {error.reason}"}}).encode()
        return 502, message, "application/json"


class HarnessHandler(BaseHTTPRequestHandler):
    server_version = "OpenAIHarness/1.0"

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")

    def send_bytes(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            body = (ROOT / "index.html").read_bytes()
            self.send_bytes(200, body, "text/html; charset=utf-8")
            return

        if self.path == "/api/models":
            status, body, content_type = upstream_request("/models")
            self.send_bytes(status, body, content_type)
            return

        self.send_bytes(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            self.send_bytes(404, b"Not found", "text/plain; charset=utf-8")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            if not payload.get("model") or not payload.get("messages"):
                raise ValueError("model and messages are required")
        except (ValueError, json.JSONDecodeError) as error:
            body = json.dumps({"error": {"message": str(error)}}).encode()
            self.send_bytes(400, body, "application/json")
            return

        status, body, content_type = upstream_request("/chat/completions", "POST", payload)
        self.send_bytes(status, body, content_type)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), HarnessHandler)
    print(f"OpenAI harness listening on http://{args.host}:{args.port}")
    print(f"Upstream model API: {UPSTREAM}")
    server.serve_forever()


if __name__ == "__main__":
    main()
