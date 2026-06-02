"""Universal Video Downloader."""
from __future__ import annotations

from .base import DownloadOptions, DownloadResult
from .registry import ProviderRegistry

__all__ = ["DownloadOptions", "DownloadResult", "ProviderRegistry", "download"]


def download(url: str, options: DownloadOptions | None = None) -> DownloadResult:
    """Download a video from any supported URL."""
    if options is None:
        options = DownloadOptions()
    registry = ProviderRegistry.default()
    provider = registry.find(url)
    if provider is None:
        return DownloadResult(success=False, error="No provider found for URL", provider=None)
    return provider.download(url, options)
