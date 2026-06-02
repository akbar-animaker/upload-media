"""yt-dlp wrapper used by multiple providers."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from .base import DownloadOptions, DownloadResult


class _YtdlpQuietLogger:
    """Suppress yt-dlp console noise when a provider will try another method next."""

    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        pass

    def error(self, msg: str) -> None:
        pass


def ytdlp_download(
    url: str,
    options: DownloadOptions,
    provider: str = "yt-dlp",
    extra_opts: Optional[dict] = None,
) -> DownloadResult:
    """Download using yt-dlp and return a DownloadResult."""
    try:
        import yt_dlp  # type: ignore[import]
    except ImportError:
        return DownloadResult(
            success=False,
            error="yt-dlp is not installed. Run: pip install yt-dlp",
            provider=provider,
        )

    options.output_dir.mkdir(parents=True, exist_ok=True)

    # Build format selector from quality option
    if options.quality == "best":
        fmt = "bestvideo+bestaudio/best"
    elif options.quality == "worst":
        fmt = "worstvideo+worstaudio/worst"
    elif options.quality.endswith("p"):
        height = options.quality[:-1]
        fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"
    else:
        fmt = "bestvideo+bestaudio/best"

    outtmpl = str(options.output_dir / (options.filename or "%(title)s.%(ext)s"))

    ydl_opts: dict = {
        "format": fmt,
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": _YtdlpQuietLogger(),
        "socket_timeout": options.timeout,
        "retries": options.retries,
    }

    if options.cookies_file:
        ydl_opts["cookiefile"] = str(options.cookies_file)

    if options.headers:
        ydl_opts["http_headers"] = options.headers

    if extra_opts:
        ydl_opts.update(extra_opts)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info is None:
                return DownloadResult(success=False, error="yt-dlp returned no info", provider=provider)

            # Resolve actual downloaded filename
            filepath = Path(ydl.prepare_filename(info))
            # Handle merged files (e.g., .mkv when merging)
            if not filepath.exists():
                for ext in (".mp4", ".mkv", ".webm"):
                    candidate = filepath.with_suffix(ext)
                    if candidate.exists():
                        filepath = candidate
                        break

            return DownloadResult(success=filepath.exists(), filepath=filepath if filepath.exists() else None,
                                  provider=provider,
                                  error=None if filepath.exists() else "Output file not found after download")

    except Exception as e:
        return DownloadResult(success=False, error=str(e), provider=provider)
