"""HLS (.m3u8) and MPEG-DASH (.mpd) provider.

Uses yt-dlp (preferred) or ffmpeg as fallback for stream muxing.
"""
from __future__ import annotations

import re
import subprocess
import shutil
from urllib.parse import urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class HLSProvider(BaseProvider):
    name = "HLS"

    def can_handle(self, url: str) -> bool:
        path = urlparse(url).path.lower()
        q = urlparse(url).query.lower()
        return path.endswith(".m3u8") or ".m3u8" in q

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result
        return self._ffmpeg_fallback(url, options)

    def _ffmpeg_fallback(self, url: str, options: DownloadOptions) -> DownloadResult:
        if not shutil.which("ffmpeg"):
            return DownloadResult(
                success=False,
                error="Neither yt-dlp nor ffmpeg is available for HLS download",
                provider=self.name,
            )
        title = "hls_stream"
        out = self._output_path(options, title, ".mp4")
        cmd = [
            "ffmpeg", "-y",
            "-i", url,
            "-c", "copy",
            str(out),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return DownloadResult(success=True, filepath=out, provider=self.name)
        except subprocess.CalledProcessError as e:
            return DownloadResult(success=False, error=e.stderr.decode()[:500], provider=self.name)


class DASHProvider(BaseProvider):
    name = "DASH"

    def can_handle(self, url: str) -> bool:
        path = urlparse(url).path.lower()
        return path.endswith(".mpd")

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        if not shutil.which("ffmpeg"):
            return DownloadResult(
                success=False,
                error="Neither yt-dlp nor ffmpeg is available for DASH download",
                provider=self.name,
            )
        title = "dash_stream"
        out = self._output_path(options, title, ".mp4")
        cmd = ["ffmpeg", "-y", "-i", url, "-c", "copy", str(out)]
        try:
            subprocess.run(cmd, check=True, capture_output=True)
            return DownloadResult(success=True, filepath=out, provider=self.name)
        except subprocess.CalledProcessError as e:
            return DownloadResult(success=False, error=e.stderr.decode()[:500], provider=self.name)
