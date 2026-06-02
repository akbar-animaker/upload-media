"""Generic webpage provider.

Last-resort provider that:
1. Fetches the page HTML
2. Scans for embedded video URLs (MP4/WebM/MOV, HLS, DASH, iframes with known providers)
3. Recursively delegates to the appropriate provider

Also tries yt-dlp as a catch-all for platforms it natively supports.
"""
from __future__ import annotations

import re
import requests
from urllib.parse import urljoin, urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


_DIRECT_RE = re.compile(
    r'(https?://[^\s"\'<>]+\.(?:mp4|webm|mov|avi|mkv|m4v|flv|ts)(?:\?[^\s"\'<>]*)?)',
    re.IGNORECASE,
)
_HLS_RE = re.compile(
    r'(https?://[^\s"\'<>]+\.m3u8(?:\?[^\s"\'<>]*)?)',
    re.IGNORECASE,
)
_DASH_RE = re.compile(
    r'(https?://[^\s"\'<>]+\.mpd(?:\?[^\s"\'<>]*)?)',
    re.IGNORECASE,
)
_IFRAME_RE = re.compile(
    r'<iframe[^>]+src=["\']([^"\']+)["\']',
    re.IGNORECASE,
)

# Sites yt-dlp handles well — try it before page scraping.
_YTDLP_FIRST_DOMAINS = frozenset({
    "youtube.com", "youtu.be",
    "twitter.com", "x.com",
    "facebook.com", "fb.watch",
    "instagram.com",
    "tiktok.com",
    "twitch.tv",
    "rumble.com",
    "linkedin.com",
    "vimeo.com",
    "dailymotion.com",
    "reddit.com",
})


class GenericProvider(BaseProvider):
    name = "Generic"

    def can_handle(self, url: str) -> bool:
        # Handles any http/https URL as a last resort
        return url.startswith("http://") or url.startswith("https://")

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        domain = self._domain(url)

        # Custom hosts (e.g. vmaker.com): scrape first so yt-dlp doesn't print
        # "ERROR: Unsupported URL" before the scrape fallback succeeds.
        if not any(d in domain for d in _YTDLP_FIRST_DOMAINS):
            scraped = self._scrape_and_download(url, options)
            if scraped.success:
                return scraped
            return ytdlp_download(url, options, provider=self.name)

        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result
        return self._scrape_and_download(url, options)

    def _scrape_and_download(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            r = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=options.timeout,
            )
            r.raise_for_status()
        except Exception as e:
            return DownloadResult(success=False, error=f"Page fetch failed: {e}", provider=self.name)

        html = r.text

        # Priority 1: direct video files
        for m in _DIRECT_RE.finditer(html):
            video_url = m.group(1)
            from .direct import DirectFileProvider
            res = DirectFileProvider().download(video_url, options)
            if res.success:
                return res

        # Priority 2: HLS playlists
        for m in _HLS_RE.finditer(html):
            from .hls import HLSProvider
            res = HLSProvider().download(m.group(1), options)
            if res.success:
                return res

        # Priority 3: DASH manifests
        for m in _DASH_RE.finditer(html):
            from .hls import DASHProvider
            res = DASHProvider().download(m.group(1), options)
            if res.success:
                return res

        # Priority 4: iframes — re-run through the full registry
        from ..registry import ProviderRegistry
        registry = ProviderRegistry.default()
        for m in _IFRAME_RE.finditer(html):
            iframe_url = urljoin(url, m.group(1))
            # Don't recurse into another generic page
            provider = registry.find(iframe_url)
            if provider and not isinstance(provider, GenericProvider):
                res = provider.download(iframe_url, options)
                if res.success:
                    return res

        return DownloadResult(
            success=False,
            error="No downloadable video found on the page",
            provider=self.name,
        )
