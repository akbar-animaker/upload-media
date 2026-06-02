"""Brightcove provider.

Brightcove embeds are served via players.brightcove.net.  The player config
URL returns JSON that includes rendition URLs when the policy key is public.
We also try the Playback API (v1) with the account/video IDs found in the embed.
"""
from __future__ import annotations

import re
import json
import requests
from urllib.parse import urlparse

from ..base import BaseProvider, DownloadOptions, DownloadResult
from ..ytdlp_helper import ytdlp_download


class BrightcoveProvider(BaseProvider):
    name = "Brightcove"

    def can_handle(self, url: str) -> bool:
        d = self._domain(url)
        return "players.brightcove.net" in d or "bcove.video" in d or "brightcove.com" in d

    def download(self, url: str, options: DownloadOptions) -> DownloadResult:
        # yt-dlp has a Brightcove extractor that handles the policy-key auth
        result = ytdlp_download(url, options, provider=self.name)
        if result.success:
            return result

        # Manual fallback: parse account/player/video from URL or page
        return self._manual_download(url, options)

    def _manual_download(self, url: str, options: DownloadOptions) -> DownloadResult:
        """Try to extract a direct MP4 from the Brightcove Playback API."""
        try:
            ids = self._extract_ids(url)
            if not ids:
                return DownloadResult(success=False, error="Could not parse Brightcove IDs", provider=self.name)

            account_id, video_id, policy_key = ids
            api_url = (
                f"https://edge.api.brightcove.com/playback/v1/accounts/{account_id}/videos/{video_id}"
            )
            headers = {
                "Accept": f"application/json;pk={policy_key}",
                "User-Agent": "Mozilla/5.0",
            }
            r = requests.get(api_url, headers=headers, timeout=options.timeout)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

        sources = data.get("sources", [])
        mp4_sources = [s for s in sources if s.get("container") == "MP4" and s.get("src")]
        if not mp4_sources:
            mp4_sources = [s for s in sources if s.get("src", "").endswith(".mp4")]

        if not mp4_sources:
            return DownloadResult(success=False, error="No MP4 sources found in Brightcove response", provider=self.name)

        mp4_sources.sort(key=lambda s: s.get("height", 0) or 0, reverse=True)
        best_url = mp4_sources[0]["src"]
        title = data.get("name", video_id)

        try:
            resp = requests.get(best_url, stream=True, timeout=options.timeout)
            resp.raise_for_status()
            out = self._output_path(options, title, ".mp4")
            with open(out, "wb") as f:
                for chunk in resp.iter_content(chunk_size=1 << 20):
                    f.write(chunk)
            return DownloadResult(success=True, filepath=out, provider=self.name)
        except Exception as e:
            return DownloadResult(success=False, error=str(e), provider=self.name)

    def _extract_ids(self, url: str) -> tuple[str, str, str] | None:
        """Return (account_id, video_id, policy_key) from the player URL."""
        # URL pattern: /v1/services/mobile/streaming/accounts/<acct>/players/<player>/...
        # Or the embed URL: players.brightcove.net/<account>/<player>_default/index.html?videoId=<vid>
        m = re.search(r"brightcove\.net/(\d+)/", url)
        account_id = m.group(1) if m else None

        m2 = re.search(r"videoId=(\d+)", url)
        video_id = m2.group(1) if m2 else None

        if not (account_id and video_id):
            return None

        # Policy key must be obtained from the player config
        try:
            player_m = re.search(r"brightcove\.net/\d+/([^/]+)_default", url)
            player_id = player_m.group(1) if player_m else "default"
            config_url = f"https://players.brightcove.net/{account_id}/{player_id}_default/config.json"
            r = requests.get(config_url, timeout=10)
            cfg = r.json()
            policy_key = cfg.get("video_cloud", {}).get("policy_key", "")
        except Exception:
            policy_key = ""

        return account_id, video_id, policy_key
