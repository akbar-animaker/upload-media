"""Vimeo provider.

Uses yt-dlp for Vimeo since it handles auth, private links with passwords,
unlisted videos, and HLS/DASH manifests robustly.
"""
from __future__ import annotations

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class VimeoProvider(BaseProvider):
    name = "Vimeo"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "vimeo.com" in d or "player.vimeo.com" in d

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        return ytdlp_download(url, options, provider=self.name)
