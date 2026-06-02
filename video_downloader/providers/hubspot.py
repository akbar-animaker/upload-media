"""HubSpot Video provider.

HubSpot Video (formerly Vidyard-powered) can appear as:
  - play.hubspotvideo.com/v/<id>
  - embed.hubspotvideo.com/v/<id>
  - f.hubspotusercontent*.net  (CDN direct)

Strategy: load the embed page and look for a direct MP4 or HLS URL.
Fall back to yt-dlp.
"""
from __future__ import annotations

import re
import json
import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class HubSpotVideoProvider(BaseProvider):
    name = "HubSpotVideo"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "hubspotvideo.com" in d or "hubspot.com/video" in url

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # yt-dlp first
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        # Scrape the player page
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=options.timeout)
            r.raise_for_status()

            # Look for Vidyard UUID (HubSpot video is Vidyard-based)
            m = re.search(r'vidyard\.com/player/([a-zA-Z0-9_-]+)', r.text)
            if m:
                from ..providers.vidyard import VidyardProvider
                return VidyardProvider().download(
                    f"https://play.vidyard.com/{m.group(1)}", options
                )

            # Look for direct MP4
            m = re.search(r'(https://[^"\']+\.mp4[^"\']*)', r.text)
            if m:
                from ..providers.direct import DirectFileProvider
                return DirectFileProvider().download(m.group(1), options)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

        return DownloadResult(success=False, error="Could not extract HubSpot video URL", provider=self.name)
