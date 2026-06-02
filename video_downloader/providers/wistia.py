"""Wistia provider.

Wistia exposes a JSON API:
  https://fast.wistia.com/embed/medias/<media_id>.json

The response contains an array of assets with their URLs and dimensions.
"""
from __future__ import annotations

import re
import json
import requests
from urllib.parse import parse_qs, urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult

_VIDEO_ASSET_TYPES = frozenset({
    "original",
    "mp4_video",
    "iphone_video",
    "md_mp4_video",
    "hd_mp4_video",
    "mpeg4_video",
})


class WistiaProvider(BaseProvider):
    name = "Wistia"

    _API = "https://fast.wistia.com/embed/medias/{media_id}.json"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "wistia.com" in d or "wistia.net" in d or "wi.st" in d

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        media_id = self._extract_id(url)
        if not media_id:
            return DownloadResult(success=False, error="Cannot extract Wistia media ID", provider=self.name)

        try:
            r = requests.get(self._API.format(media_id=media_id), timeout=options.timeout)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return DownloadResult(success=False, error=f"API request failed: {e}", provider=self.name)

        assets = data.get("media", {}).get("assets", [])
        if not assets:
            return DownloadResult(success=False, error="No assets found in Wistia response", provider=self.name)

        video_assets = [
            a for a in assets
            if a.get("type") in _VIDEO_ASSET_TYPES and a.get("url")
        ]
        if not video_assets:
            video_assets = [
                a for a in assets
                if a.get("url") and a.get("type") not in ("still_image", "storyboard")
            ]

        # Sort by height descending (best quality first)
        def _quality(a: dict) -> int:
            return a.get("height", 0) if options.quality == "best" else -a.get("height", 0)

        video_assets.sort(key=_quality, reverse=True)
        best = video_assets[0]
        video_url = best["url"]
        # Force HTTPS
        video_url = video_url.replace("http://", "https://")

        title = data.get("media", {}).get("name", media_id)
        try:
            return self._stream(video_url, options, title)
        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    def _extract_id(self, url: str) -> str | None:
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        for key in ("wmediaid", "media_id", "mediaId"):
            if key in qs and qs[key][0]:
                return qs[key][0]

        patterns = [
            r"wistia\.com/medias/([a-z0-9]+)",
            r"wistia\.com/embed/iframe/([a-z0-9]+)",
            r"wi\.st/medias/([a-z0-9]+)",
            r"fast\.wistia\.(?:com|net)/embed/iframe/([a-z0-9]+)",
            r"wistia_async_([a-z0-9]+)",
        ]
        for p in patterns:
            m = re.search(p, url, re.IGNORECASE)
            if m:
                return m.group(1)
        return None

    def _stream(self, url: str, options: DownloadOptions, title: str) -> DownloadResult:
        headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://wistia.com/"}
        r = requests.get(url, headers=headers, stream=True, timeout=options.timeout)
        r.raise_for_status()
        ct = r.headers.get("Content-Type", "")
        suffix = ".webm" if "webm" in ct else ".mp4"
        out = self._output_path(options, title, suffix)
        with open(out, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
        return DownloadResult(success=True, filepath=out, provider=self.name)
