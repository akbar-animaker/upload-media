"""Loom provider — uses yt-dlp (Loom API/page format changes often)."""
from __future__ import annotations

import json
import re

import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download

_DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}


class LoomProvider(BaseProvider):
    name = "Loom"

    def can_handle(self, url: str) -> bool:
        return "loom.com/share/" in url or "loom.com/embed/" in url

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        video_id = self._extract_id(url)
        if not video_id:
            return DownloadResult(
                success=False,
                error="Cannot extract Loom video ID",
                provider=self.name,
            )

        # Primary: yt-dlp (handles luna.loom.com HLS + signed URLs)
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        # Fallback: scrape Apollo state from share page
        direct_url = self._resolve_from_apollo(url)
        if direct_url:
            try:
                return self._stream_download(direct_url, options, video_id)
            except Exception as e:
                return DownloadResult(success=False, error=str(e), provider=self.name)

        err = result.error or "Could not resolve Loom video URL"
        return DownloadResult(success=False, error=err, provider=self.name)

    def _extract_id(self, url: str) -> str | None:
        m = re.search(r"loom\.com/(?:share|embed)/([a-f0-9\-]+)", url)
        return m.group(1) if m else None

    def _resolve_from_apollo(self, page_url: str) -> str | None:
        try:
            r = requests.get(
                page_url,
                headers=_DEFAULT_HEADERS,
                timeout=15,
            )
            r.raise_for_status()
            m = re.search(
                r"window\.__APOLLO_STATE__\s*=\s*(\{.*?\});\s*\n",
                r.text,
                re.DOTALL,
            )
            if not m:
                return None
            blob = json.dumps(json.loads(m.group(1)))
            # Prefer HLS playlist, then any luna.loom.com resource URL
            for pattern in (
                r"(https://luna\.loom\.com/id/[^\"\\]+mediaplaylist[^\"\\]*)",
                r"(https://luna\.loom\.com/id/[^\"\\]+playlist[^\"\\]*)",
                r"(https://luna\.loom\.com/id/[^\"\\]+)",
            ):
                found = re.search(pattern, blob)
                if found:
                    return found.group(1)
        except Exception:
            pass
        return None

    def _stream_download(
        self, url: str, options: DownloadOptions, title: str
    ) -> DownloadResult:
        # HLS URLs need ffmpeg via yt-dlp; delegate if not a direct file
        if ".m3u8" in url:
            return ytdlp_download(url, options, provider=self.name)

        headers = dict(_DEFAULT_HEADERS)
        headers.update(options.headers)
        r = requests.get(
            url, headers=headers, stream=True, timeout=options.timeout
        )
        r.raise_for_status()

        suffix = ".mp4"
        ct = r.headers.get("Content-Type", "")
        if "webm" in ct:
            suffix = ".webm"

        out = self._output_path(options, title, suffix)
        with open(out, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)

        return DownloadResult(success=True, filepath=out, provider=self.name)
