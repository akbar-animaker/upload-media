"""Bunny Stream provider.

Bunny Stream video URLs follow the pattern:
  https://iframe.mediadelivery.net/embed/<library_id>/<video_id>
  https://<pullzone>.b-cdn.net/...

The embed page contains an HLS playlist URL which we download with yt-dlp or ffmpeg.
"""
from __future__ import annotations

import re
import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class BunnyStreamProvider(BaseProvider):
    name = "BunnyStream"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "mediadelivery.net" in d or "b-cdn.net" in d

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # First try yt-dlp (handles the HLS inside the embed)
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        # Manual fallback: scrape the embed page for the HLS playlist
        return self._manual(url, options)

    def _manual(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            headers = {
                "User-Agent": "Mozilla/5.0",
                "Referer": url,
            }
            r = requests.get(url, headers=headers, timeout=options.timeout)
            r.raise_for_status()

            # Look for HLS playlist URL
            m = re.search(r'"(https://[^"]+\.m3u8[^"]*)"', r.text)
            if not m:
                return DownloadResult(
                    success=False,
                    error="Could not find HLS playlist in Bunny Stream page",
                    provider=self.name,
                )
            hls_url = m.group(1)
            # Delegate HLS download to yt-dlp
            from ..providers.hls import HLSProvider
            hls = HLSProvider()
            return hls.download(hls_url, options)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)
