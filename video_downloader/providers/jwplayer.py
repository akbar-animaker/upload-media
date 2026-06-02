"""JW Player hosted video provider.

JW Player videos can be identified by:
  - cdn.jwplayer.com/v2/media/<media_id>  (API endpoint)
  - content.jwplatform.com/videos/<media_id>-<hash>.mp4
  - Any page that embeds a JW Player instance (jwplayer.js)

We hit the JW Delivery API which returns a JSON manifest with sources.
"""
from __future__ import annotations

import re
import json
import requests

from urllib.parse import urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class JWPlayerProvider(BaseProvider):
    name = "JWPlayer"

    _DELIVERY_API = "https://cdn.jwplayer.com/v2/media/{media_id}"

    def can_handle(self, url: str) -> bool:
        path = urlparse(url).path.lower()
        # Direct stream manifests → HLS/DASH providers (registered after JWPlayer)
        if path.endswith(".m3u8") or path.endswith(".mpd"):
            return False
        d = self._domain(url)
        return (
            "cdn.jwplayer.com" in d
            or "jwplatform.com" in d
            or "jwpcdn.com" in d
            or self._extract_media_id(url) is not None
        )

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # Master manifest URL (e.g. content.jwplatform.com/manifests/ID.m3u8)
        if urlparse(url).path.lower().endswith(".m3u8"):
            return ytdlp_download(url, options, provider=self.name)

        media_id = self._extract_media_id(url)
        if not media_id:
            # Try to find a media ID embedded in the page
            media_id = self._scrape_media_id(url, options)
        if not media_id:
            return DownloadResult(success=False, error="Cannot extract JW Player media ID", provider=self.name)

        try:
            r = requests.get(self._DELIVERY_API.format(media_id=media_id), timeout=options.timeout)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return DownloadResult(success=False, error=f"JW Delivery API failed: {e}", provider=self.name)

        playlist = data.get("playlist", [])
        if not playlist:
            return DownloadResult(success=False, error="Empty JW Player playlist", provider=self.name)

        item = playlist[0]
        sources = item.get("sources", [])
        mp4 = [s for s in sources if s.get("type") == "video/mp4" and s.get("file")]
        if not mp4:
            mp4 = [s for s in sources if s.get("file", "").endswith(".mp4")]
        hls = [s for s in sources if s.get("file", "").endswith(".m3u8")]

        if not mp4 and hls:
            hls.sort(key=lambda s: s.get("height", 0) or 0, reverse=True)
            return ytdlp_download(hls[0]["file"], options, provider=self.name)

        if not mp4:
            return DownloadResult(success=False, error="No MP4 or HLS sources in JW Player playlist", provider=self.name)

        mp4.sort(key=lambda s: s.get("height", 0) or 0, reverse=True)
        video_url = mp4[0]["file"]
        title = item.get("title", media_id)

        try:
            resp = requests.get(video_url, stream=True, timeout=options.timeout)
            resp.raise_for_status()
            out = self._output_path(options, title, ".mp4")
            with open(out, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
            return DownloadResult(success=True, filepath=out, provider=self.name)
        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    def _extract_media_id(self, url: str) -> str | None:
        patterns = [
            r"cdn\.jwplayer\.com/v2/media/([A-Za-z0-9]+)",
            r"content\.jwplatform\.com/manifests/([A-Za-z0-9]+)",
            r"content\.jwplatform\.com/videos/([A-Za-z0-9]+)",
            r"jwplatform\.com/v1/videos/([A-Za-z0-9]+)",
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None

    def _scrape_media_id(self, url: str, options: DownloadOptions) -> str | None:
        try:
            r = requests.get(url, timeout=options.timeout,
                             headers={"User-Agent": "Mozilla/5.0"})
            # Look for jwplayer("...").setup({... mediaid: "..."})
            m = re.search(r'mediaid["\s]*:\s*["\']([A-Za-z0-9]+)["\']', r.text)
            if m:
                return m.group(1)
            # Or file: "https://cdn.jwplayer.com/videos/<id>-..."
            m = re.search(r'jwplayer\.com/videos/([A-Za-z0-9]+)', r.text)
            if m:
                return m.group(1)
        except Exception:
            pass
        return None
