"""Cloudflare Stream provider.

Cloudflare Stream URLs:
  https://iframe.cloudflarestream.com/<uid>
  https://customer-<code>.cloudflarestream.com/<uid>/manifest/video.m3u8
  https://videodelivery.net/<uid>/manifest/video.m3u8

We construct the HLS manifest URL from the UID and use the HLS provider to download.
"""
from __future__ import annotations

import re
import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class CloudflareStreamProvider(BaseProvider):
    name = "CloudflareStream"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return (
            "cloudflarestream.com" in d
            or "videodelivery.net" in d
            or "iframe.cloudflarestream.com" in d
        )

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # Try yt-dlp first
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        uid = self._extract_uid(url)
        if not uid:
            return DownloadResult(success=False, error="Cannot extract Cloudflare Stream UID", provider=self.name)

        hls_url = f"https://videodelivery.net/{uid}/manifest/video.m3u8"
        from ..providers.hls import HLSProvider
        return HLSProvider().download(hls_url, options)

    def _extract_uid(self, url: str) -> str | None:
        patterns = [
            r"cloudflarestream\.com/([a-f0-9]{32})",
            r"videodelivery\.net/([a-f0-9]{32})",
            r"iframe\.cloudflarestream\.com/([a-f0-9]{32})",
        ]
        for p in patterns:
            m = re.search(p, url)
            if m:
                return m.group(1)
        return None
