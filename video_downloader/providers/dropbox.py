"""Dropbox shared link provider.

Dropbox shared links for video files can be downloaded directly by
replacing `?dl=0` with `?dl=1` (or `&dl=1`) in the URL.
"""
from __future__ import annotations

import re
import requests
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from ..base import BaseProvider, DownloadOptions, DownloadResult


class DropboxProvider(BaseProvider):
    name = "Dropbox"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "dropbox.com" in d or "dl.dropboxusercontent.com" in d

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        try:
            direct_url = self._make_direct(url)
            headers = {"User-Agent": "Mozilla/5.0"}
            r = requests.head(direct_url, headers=headers, allow_redirects=True, timeout=options.timeout)
            r.raise_for_status()

            # Determine extension from content-type or URL
            ct = r.headers.get("Content-Type", "")
            suffix = self._suffix_from_ct(ct) or self._suffix_from_url(url) or ".mp4"

            # Derive title from the URL path
            path = urlparse(url).path
            title = path.split("/")[-1].rsplit(".", 1)[0] or "dropbox_video"
            out = self._output_path(options, title, suffix)

            r2 = requests.get(direct_url, headers=headers, stream=True, timeout=options.timeout)
            r2.raise_for_status()
            with open(out, "wb") as f:
                for chunk in r2.iter_content(chunk_size=1 << 20):
                    f.write(chunk)

            return DownloadResult(success=True, filepath=out, provider=self.name)

        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    # ------------------------------------------------------------------ #

    @staticmethod
    def _make_direct(url: str) -> str:
        """Convert a Dropbox share link to a direct download URL."""
        url = url.replace("www.dropbox.com", "dl.dropboxusercontent.com")
        url = re.sub(r"[?&]dl=0", "", url)
        sep = "&" if "?" in url else "?"
        return url + sep + "dl=1"

    @staticmethod
    def _suffix_from_ct(ct: str) -> str | None:
        mapping = {
            "video/mp4": ".mp4",
            "video/webm": ".webm",
            "video/quicktime": ".mov",
            "video/x-msvideo": ".avi",
            "video/x-matroska": ".mkv",
        }
        for mime, ext in mapping.items():
            if mime in ct:
                return ext
        return None

    @staticmethod
    def _suffix_from_url(url: str) -> str | None:
        path = urlparse(url).path.lower()
        for ext in (".mp4", ".webm", ".mov", ".avi", ".mkv"):
            if path.endswith(ext):
                return ext
        return None
