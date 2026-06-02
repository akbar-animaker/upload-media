"""Public AWS S3 URL provider.

Handles public S3 URLs in several formats:
  - https://<bucket>.s3.amazonaws.com/<key>
  - https://s3.amazonaws.com/<bucket>/<key>
  - https://s3.<region>.amazonaws.com/<bucket>/<key>
  - https://<bucket>.s3-<region>.amazonaws.com/<key>
"""
from __future__ import annotations

import re
import requests
from urllib.parse import urlparse, unquote

from ..base import BaseProvider, DownloadOptions, DownloadResult
from .direct import DirectFileProvider


class S3Provider(BaseProvider):
    name = "S3"

    _S3_PATTERN = re.compile(
        r"(s3[\.\-](?:[a-z0-9\-]+\.)?amazonaws\.com|"
        r"[a-z0-9\-]+\.s3[\.\-](?:[a-z0-9\-]+\.)?amazonaws\.com)"
    )

    def can_handle(self, url: str) -> bool:
        return bool(self._S3_PATTERN.search(self._domain(url)))

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # Public S3 is just a direct file download
        return DirectFileProvider().download(url, options)
