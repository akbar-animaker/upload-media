"""Vidyard provider.

Vidyard exposes a player config JSON:
  https://play.vidyard.com/player/<uuid>.json
"""
from __future__ import annotations

import re
import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult


class VidyardProvider(BaseProvider):
    name = "Vidyard"

    _API = "https://play.vidyard.com/player/{uuid}.json"

    def can_handle(self, url: str) -> bool:
        return "vidyard.com" in self._domain(url)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        uuid = self._extract_uuid(url)
        if not uuid:
            return DownloadResult(success=False, error="Cannot extract Vidyard UUID", provider=self.name)

        try:
            r = requests.get(self._API.format(uuid=uuid), timeout=options.timeout)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return DownloadResult(success=False, error=f"API request failed: {e}", provider=self.name)

        payload = data.get("payload", {})
        chapters = payload.get("chapters", [])
        if not chapters:
            return DownloadResult(success=False, error="No chapters found in Vidyard response", provider=self.name)

        # First chapter; pick highest-resolution source
        sources = chapters[0].get("sources", {})
        mp4_sources = sources.get("mp4", [])
        if not mp4_sources:
            return DownloadResult(success=False, error="No MP4 sources found", provider=self.name)

        mp4_sources.sort(key=lambda s: s.get("height", 0), reverse=(options.quality != "worst"))
        best = mp4_sources[0]
        video_url = best.get("url") or best.get("cdn_url", "")
        if not video_url:
            return DownloadResult(success=False, error="Could not find video URL in Vidyard response", provider=self.name)

        title = payload.get("name", uuid)
        try:
            headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://vidyard.com/"}
            resp = requests.get(video_url, headers=headers, stream=True, timeout=options.timeout)
            resp.raise_for_status()
            out = self._output_path(options, title, ".mp4")
            with open(out, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
            return DownloadResult(success=True, filepath=out, provider=self.name)
        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    def _extract_uuid(self, url: str) -> str | None:
        m = re.search(r"vidyard\.com/(?:watch/|share/|player/)?([a-zA-Z0-9_-]{8,})", url)
        return m.group(1) if m else None
