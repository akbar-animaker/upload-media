"""Vmaker screen-recording share pages (vmaker.com)."""
from __future__ import annotations

import re

import requests

from ..base import BaseProvider, DownloadOptions, DownloadResult

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
_RECORD_RE = re.compile(
    r"https?://[^\s\"'<>\\]+\.(?:mp4|webm|m3u8)(?:\?[^\s\"'<>\\]*)?",
    re.IGNORECASE,
)


class VmakerProvider(BaseProvider):
    name = "Vmaker"

    def can_handle(self, url: str) -> bool:
        return "vmaker.com" in self._domain(url)

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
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
                success=False, error=f"Page fetch failed: {e}", provider=self.name
            )

        record_id = self._record_id(url)
        candidates: list[str] = []

        for m in _RECORD_RE.finditer(html):
            candidates.append(m.group(0))

        if record_id:
            for c in candidates:
                if record_id in c:
                    return self._fetch_video(c, options, record_id)

        if candidates:
            return self._fetch_video(candidates[0], options, record_id or "vmaker")

        return DownloadResult(
            success=False,
            error="No video URL found on this Vmaker page (login may be required)",
            provider=self.name,
        )

    @staticmethod
    def _record_id(url: str) -> str | None:
        m = re.search(r"/record/([A-Za-z0-9]+)", url)
        return m.group(1) if m else None

    def _fetch_video(
        self, video_url: str, options: DownloadOptions, title: str
    ) -> DownloadResult:
        if ".m3u8" in video_url.lower():
            from .hls import HLSProvider
            return HLSProvider().download(video_url, options)

        headers = {"User-Agent": _UA}
        r = requests.get(
            video_url, headers=headers, stream=True, timeout=options.timeout
        )
        r.raise_for_status()
        suffix = ".webm" if "webm" in r.headers.get("Content-Type", "") else ".mp4"
        out = self._output_path(options, title, suffix)
        with open(out, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
        return DownloadResult(success=True, filepath=out, provider=self.name)
