"""Shared yt-dlp provider mixin."""
from __future__ import annotations

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class YtDlpSiteProvider(BaseProvider):
    """Base for platforms handled primarily by yt-dlp."""

    name: str = "YtDlpSite"
    domains: tuple[str, ...] = ()

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        u = url.lower()
        return any(dom in d or dom in u for dom in self.domains)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        return ytdlp_download(url, options, provider=self.name)
