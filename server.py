#!/usr/bin/env python3
"""Local web server: download videos via Python, play from /downloads/."""
from __future__ import annotations

import json
import mimetypes
import os
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

_CHUNK_SIZE = 1024 * 256  # 256 KiB

from video_downloader import DownloadOptions, ProviderRegistry

ROOT = Path(__file__).resolve().parent
DOWNLOADS = ROOT / "downloads"
PLAYER_HTML = ROOT / "player.html"

# Configurable via environment so the same code runs locally and in Docker.
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))


def _cookies_file() -> Path | None:
    """Return the cookies file path if one is configured and present.

    Set COOKIES_FILE (e.g. to a mounted /cookies/cookies.txt in Docker) to
    enable authenticated downloads through the web UI.
    """
    raw = os.environ.get("COOKIES_FILE", "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    return path if path.is_file() else None


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        print(f"  [{self.log_date_time_string()}] {args[0]} {args[1]}")

    def _send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _write_chunks(self, data: bytes) -> bool:
        try:
            self.wfile.write(data)
            return True
        except (ConnectionResetError, BrokenPipeError):
            # Browser closed the connection (seek, tab close, new video load)
            return False

    def _stream_file(self, path: Path, start: int, length: int) -> None:
        with path.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(_CHUNK_SIZE, remaining))
                if not chunk:
                    break
                if not self._write_chunks(chunk):
                    return
                remaining -= len(chunk)

    def _send_file(self, path: Path, content_type: str) -> None:
        size = path.stat().st_size
        is_video = content_type.startswith("video/") or content_type in (
            "application/octet-stream",
        )

        range_header = self.headers.get("Range") if is_video else None
        start = 0
        end = size - 1
        status = 200

        if range_header:
            match = re.match(r"bytes=(\d+)-(\d*)", range_header)
            if match:
                start = int(match.group(1))
                if match.group(2):
                    end = int(match.group(2))
                end = min(end, size - 1)
                if start <= end:
                    status = 206

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        self._stream_file(path, start, length)

    def handle_error(self, request, client_address) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            if PLAYER_HTML.is_file():
                return self._send_file(PLAYER_HTML, "text/html; charset=utf-8")
            self._send_json(500, {"error": "player.html not found"})
            return

        if path == "/api/providers":
            registry = ProviderRegistry.default()
            names = [p.name for p in registry._providers]
            return self._send_json(200, {"providers": names})

        if path.startswith("/downloads/"):
            name = unquote(path[len("/downloads/") :])
            if not name or ".." in name or name.startswith("/"):
                return self._send_json(403, {"error": "invalid path"})
            file_path = (DOWNLOADS / name).resolve()
            try:
                file_path.relative_to(DOWNLOADS.resolve())
            except ValueError:
                return self._send_json(403, {"error": "forbidden"})
            if not file_path.is_file():
                return self._send_json(404, {"error": "file not found"})
            ctype = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
            return self._send_file(file_path, ctype)

        self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path

        if path != "/api/download":
            return self._send_json(404, {"error": "not found"})

        try:
            body = self._read_json_body()
        except json.JSONDecodeError:
            return self._send_json(400, {"success": False, "error": "invalid JSON body"})

        url = (body.get("url") or "").strip()
        if not url:
            return self._send_json(400, {"success": False, "error": "url is required"})

        quality = body.get("quality") or "best"
        DOWNLOADS.mkdir(parents=True, exist_ok=True)

        options = DownloadOptions(
            output_dir=DOWNLOADS.resolve(),
            quality=quality,
            cookies_file=_cookies_file(),
        )

        registry = ProviderRegistry.default()
        provider = registry.find(url)
        if provider is None:
            return self._send_json(400, {
                "success": False,
                "error": "No provider matched this URL",
            })

        print(f"→ Downloading ({provider.name}): {url}")
        result = provider.download(url, options)

        if not result.success or not result.filepath:
            err = result.error or "download failed"
            print(f"✗ Download failed: {err}", file=sys.stderr)
            return self._send_json(500, {
                "success": False,
                "error": err,
                "provider": result.provider or provider.name,
            })

        filename = result.filepath.name
        play_url = f"/downloads/{filename}"
        print(f"✓ Saved: {result.filepath}")

        return self._send_json(200, {
            "success": True,
            "provider": result.provider or provider.name,
            "filename": filename,
            "playUrl": play_url,
            "path": str(result.filepath),
        })


def main() -> int:
    DOWNLOADS.mkdir(parents=True, exist_ok=True)

    # When bound to all interfaces (e.g. in Docker) the browser lives on the
    # host, so advertise localhost and don't try to launch a browser.
    in_container = HOST in ("0.0.0.0", "::")
    display_host = "localhost" if in_container else HOST
    url = f"http://{display_host}:{PORT}/"

    server = HTTPServer((HOST, PORT), AppHandler)
    print("Universal Video Downloader — Web UI")
    print("─" * 36)
    print(f"  Open: {url}")
    print(f"  Downloads folder: {DOWNLOADS}")
    print(f"  Cookies: {_cookies_file() or 'none (set COOKIES_FILE for private videos)'}")
    print("  Press Ctrl+C to stop\n")

    if not in_container:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n→ Server stopped.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
