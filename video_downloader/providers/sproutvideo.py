"""SproutVideo provider.

SproutVideo player pages embed a JSON config that includes source URLs.
The embed URL format is: https://videos.sproutvideo.com/embed/<token>/<hash>
"""
from __future__ import annotations

import re
import json
import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult


class SproutVideoProvider(BaseProvider):
    name = "SproutVideo"

    def can_handle(self, url: str) -> bool:
        return "sproutvideo.com" in self._domain(url)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
                ),
                "Referer": "https://sproutvideo.com/",
            }
            r = requests.get(url, headers=headers, timeout=options.timeout)
            r.raise_for_status()

            # The player page contains a JS var with src URLs
            sources = self._extract_sources(r.text)
            if not sources:
                return DownloadResult(success=False, error="No video sources found on SproutVideo page", provider=self.name)

            # Pick best quality
            best = max(sources, key=lambda s: s.get("height", 0))
            video_url = best["src"]
            title = self._extract_title(r.text) or "sproutvideo"
            out = self._output_path(options, title, ".mp4")

            dl = requests.get(video_url, headers=headers, stream=True, timeout=options.timeout)
            dl.raise_for_status()
            with open(out, "wb") as f:
                for chunk in dl.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
            return DownloadResult(success=True, filepath=out, provider=self.name)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    def _extract_sources(self, html: str) -> list[dict]:
        # Look for the sources array in the JS
        m = re.search(r'"sources"\s*:\s*(\[.*?\])', html, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                pass

        # Fallback: individual src patterns
        sources = []
        for m in re.finditer(r'"src"\s*:\s*"(https[^"]+\.mp4[^"]*)"', html):
            sources.append({"src": m.group(1), "height": 0})
        return sources

    def _extract_title(self, html: str) -> str | None:
        m = re.search(r'<title>([^<]+)</title>', html, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return None
