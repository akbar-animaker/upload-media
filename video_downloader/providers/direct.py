"""Direct file provider — MP4, WebM, MOV, and other direct video URLs."""
from __future__ import annotations

import re
import requests
from pathlib import Path
from urllib.parse import urlparse, unquote

from ..base import BaseProvider, DownloadOptions, DownloadResult

_DIRECT_EXTENSIONS = (".mp4", ".webm", ".mov", ".avi", ".mkv", ".flv", ".m4v", ".ts")
_DIRECT_MIMETYPES = (
    "video/mp4", "video/webm", "video/quicktime",
    "video/x-msvideo", "video/x-matroska",
    "application/octet-stream",
)


class DirectFileProvider(BaseProvider):
    name = "DirectFile"

    def can_handle(self, url: str) -> bool:
        path = urlparse(url).path.lower()
        return any(path.endswith(ext) for ext in _DIRECT_EXTENSIONS)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            headers = dict(options.headers) or {"User-Agent": "Mozilla/5.0"}
            if "User-Agent" not in headers:
                headers["User-Agent"] = "Mozilla/5.0"

            # Stream with retries
            for attempt in range(options.retries):
                try:
                    r = requests.get(url, headers=headers, stream=True, timeout=options.timeout)
                    r.raise_for_status()
                    break
                except requests.RequestException:
                    if attempt == options.retries - 1:
                        raise

            ct = r.headers.get("Content-Type", "")
            suffix = self._infer_suffix(url, ct)
            title = self._title_from_url(url)
            out = self._output_path(options, title, suffix)

            with open(out, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 20):
                    f.write(chunk)

            return DownloadResult(success=True, filepath=out, provider=self.name)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    # ------------------------------------------------------------------ #

    @staticmethod
    def _infer_suffix(url: str, content_type: str) -> str:
        path = urlparse(url).path.lower()
        for ext in _DIRECT_EXTENSIONS:
            if path.endswith(ext):
                return ext
        if "webm" in content_type:
            return ".webm"
        if "quicktime" in content_type:
            return ".mov"
        return ".mp4"

    @staticmethod
    def _title_from_url(url: str) -> str:
        path = urlparse(url).path
        name = unquote(path.split("/")[-1])
        stem = name.rsplit(".", 1)[0] if "." in name else name
        return stem or "video"
