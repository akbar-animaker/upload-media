"""Zoom Cloud Recordings provider.

Zoom cloud recordings are served from *.zoom.us/rec/play/* or
*.zoom.us/rec/share/*.  The actual MP4 URL is embedded in the page JS.
We scrape the page and extract the download token + file URL.
"""
from __future__ import annotations

import re
import json
import requests
from pathlib import Path
from urllib.parse import urljoin, urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult


class ZoomProvider(BaseProvider):
    name = "Zoom"

    _HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    def can_handle(self, url: str) -> bool:
        return "zoom.us/rec/" in url or "zoom.us/recording/" in url

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            session = requests.Session()
            session.headers.update(self._HEADERS)
            if options.cookies_file:
                import http.cookiejar
                jar = http.cookiejar.MozillaCookieJar(str(options.cookies_file))
                jar.load()
                session.cookies = jar  # type: ignore[assignment]

            r = session.get(url, timeout=options.timeout)
            r.raise_for_status()

            mp4_url = self._extract_mp4_url(r.text, url)
            if not mp4_url:
                return DownloadResult(
                    success=False,
                    error="Could not find video URL. Recording may be password-protected.",
                    provider=self.name,
                )

            title = self._extract_title(r.text) or "zoom_recording"
            out = self._output_path(options, title, ".mp4")

            dl = session.get(mp4_url, stream=True, timeout=options.timeout)
            dl.raise_for_status()
            with open(out, "wb") as f:
                for chunk in dl.iter_content(chunk_size=1 << 20):
                    f.write(chunk)

            return DownloadResult(success=True, filepath=out, provider=self.name)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    # ------------------------------------------------------------------ #

    def _extract_mp4_url(self, html: str, base_url: str) -> str | None:
        # Pattern 1: viewMp4Url or mp4Url in a JS variable
        for pattern in [
            r'"viewMp4Url"\s*:\s*"([^"]+)"',
            r'"mp4Url"\s*:\s*"([^"]+)"',
            r'viewMp4Url\s*=\s*"([^"]+)"',
            r"'viewMp4Url'\s*:\s*'([^']+)'",
        ]:
            m = re.search(pattern, html)
            if m:
                return m.group(1)

        # Pattern 2: data blob JSON
        m = re.search(r'window\.__data__\s*=\s*({.*?})\s*;', html, re.DOTALL)
        if m:
            try:
                data = json.loads(m.group(1))
                # Walk common key paths
                for path in [["fileList", 0, "viewMp4Url"], ["recording", "viewMp4Url"]]:
                    try:
                        val = data
                        for k in path:
                            val = val[k]
                        if isinstance(val, str) and val.startswith("http"):
                            return val
                    except (KeyError, IndexError, TypeError):
                        pass
            except json.JSONDecodeError:
                pass

        return None

    def _extract_title(self, html: str) -> str | None:
        m = re.search(r'<title>([^<]+)</title>', html, re.IGNORECASE)
        return m.group(1).strip() if m else None
