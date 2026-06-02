"""Social and live-streaming platforms (yt-dlp + page scrape fallbacks)."""
from __future__ import annotations

import json
import re

import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download
from ._ytdlp_mixin import YtDlpSiteProvider

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class RumbleProvider(YtDlpSiteProvider):
    name = "Rumble"
    domains = ("rumble.com",)


class TwitchProvider(YtDlpSiteProvider):
    name = "Twitch"
    domains = ("twitch.tv", "twitch.com", "clips.twitch.tv")


class FacebookProvider(YtDlpSiteProvider):
    name = "Facebook"
    domains = ("facebook.com", "fb.watch", "fb.com", "m.facebook.com")


class LinkedInProvider(YtDlpSiteProvider):
    name = "LinkedIn"
    domains = ("linkedin.com", "lnkd.in")


class TwitterProvider(YtDlpSiteProvider):
    name = "Twitter"
    domains = ("twitter.com", "x.com", "mobile.twitter.com", "mobile.x.com")


class _ScrapeFallbackProvider(BaseProvider):
    """Try yt-dlp, then scrape embed/page for direct media URLs."""

    domains: tuple[str, ...] = ()
    _MEDIA_URL_RE = re.compile(
        r'https?://[^\s"\'<>\\]+\.(?:mp4|webm|m3u8|mov)(?:\?[^\s"\'<>\\]*)?',
        re.IGNORECASE,
    )

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        u = url.lower()
        return any(dom in d or dom in u for dom in self.domains)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result
        return self._scrape(url, options, ytdlp_error=result.error)

    def _scrape(
        self, url: str, options: DownloadOptions, ytdlp_error: str | None = None
    ) -> DownloadResult:
        try:
            r = requests.get(
                url,
                headers={"User-Agent": _UA},
                timeout=options.timeout,
                allow_redirects=True,
            )
            r.raise_for_status()
            html = r.text
        except Exception as e:
            return DownloadResult(
                success=False,
                error=f"Page fetch failed: {e}",
                provider=self.name,
            )

        candidates: list[str] = []

        for pattern in (
            r'"downloadUrl"\s*:\s*"(https?://[^"]+)"',
            r'"playback_url"\s*:\s*"(https?://[^"]+)"',
            r'"url"\s*:\s*"(https?://[^"]+\.(?:mp4|m3u8)[^"]*)"',
            r'content="(https?://[^"]+\.(?:mp4|m3u8)[^"]*)"',
        ):
            candidates.extend(re.findall(pattern, html))

        candidates.extend(m.group(0) for m in self._MEDIA_URL_RE.finditer(html))

        # JSON-LD / Next.js blobs
        for blob_match in re.finditer(
            r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
            html,
            re.DOTALL | re.IGNORECASE,
        ):
            try:
                ld = json.loads(blob_match.group(1))
                if isinstance(ld, dict) and ld.get("contentUrl"):
                    candidates.append(ld["contentUrl"])
            except json.JSONDecodeError:
                pass

        seen: set[str] = set()
        for raw in candidates:
            media_url = raw.replace("\\/", "/").replace("\\u0026", "&")
            if media_url in seen:
                continue
            seen.add(media_url)

            if ".m3u8" in media_url.lower():
                from .hls import HLSProvider
                res = HLSProvider().download(media_url, options)
            else:
                from .direct import DirectFileProvider
                res = DirectFileProvider().download(media_url, options)
            if res.success:
                return DownloadResult(
                    success=True,
                    filepath=res.filepath,
                    provider=self.name,
                )

        hint = (
            f"{self.name}: use a public share/watch link, or pass --cookies for private recordings."
        )
        return DownloadResult(
            success=False,
            error=ytdlp_error or hint,
            provider=self.name,
        )


class RiversideProvider(_ScrapeFallbackProvider):
    name = "Riverside"
    domains = ("riverside.fm", "riverside.com", "share.riverside.fm")


class StreamYardProvider(_ScrapeFallbackProvider):
    name = "StreamYard"
    domains = ("streamyard.com", "streamyard.io")
