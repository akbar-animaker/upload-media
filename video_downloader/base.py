"""Base downloader interface."""
from __future__ import annotations

import abc
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse


@dataclass
class DownloadResult:
    """Result of a download operation."""
    success: bool
    filepath: Optional[Path] = None
    error: Optional[str] = None
    provider: Optional[str] = None


@dataclass
class DownloadOptions:
    """Options controlling download behaviour."""
    output_dir: Path = field(default_factory=lambda: Path("."))
    filename: Optional[str] = None
    quality: str = "best"          # best | worst | <height>p e.g. 720p
    cookies_file: Optional[Path] = None
    headers: dict = field(default_factory=dict)
    timeout: int = 30
    retries: int = 3


class BaseProvider(abc.ABC):
    """Abstract base for all video providers."""

    name: str = "unknown"

    # ------------------------------------------------------------------ #
    # Subclasses must implement                                            #
    # ------------------------------------------------------------------ #

    @abc.abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this provider can download the given URL."""

    @abc.abstractmethod
    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        """Download the video and return a DownloadResult."""

    # ------------------------------------------------------------------ #
    # Helpers available to all providers                                   #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        """Remove characters unsafe for filenames."""
        name = re.sub(r'[\\/*?:"<>|]', "_", name)
        return name.strip()[:200]

    @staticmethod
    def _unique_path(directory: Path, stem: str, suffix: str) -> Path:
        """Return a path that does not already exist."""
        candidate = directory / f"{stem}{suffix}"
        counter = 1
        while candidate.exists():
            candidate = directory / f"{stem}_{counter}{suffix}"
            counter += 1
        return candidate

    def _output_path(self, options: DownloadOptions, title: str, suffix: str = ".mp4") -> Path:
        options.output_dir.mkdir(parents=True, exist_ok=True)
        stem = self._sanitize_filename(options.filename or title)
        return self._unique_path(options.output_dir, stem, suffix)

    @staticmethod
    def _domain(url: str) -> str:
        return urlparse(url).netloc.lower()
