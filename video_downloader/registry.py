"""Provider registry — maps URLs to the right downloader."""
from __future__ import annotations

from typing import Optional

from .base import BaseProvider


class ProviderRegistry:
    """Ordered list of providers. First match wins."""

    def __init__(self, providers: list[BaseProvider]) -> None:
        self._providers = providers

    def find(self, url: str) -> Optional[BaseProvider]:
        for p in self._providers:
            if p.can_handle(url):
                return p
        return None

    @classmethod
    def default(cls) -> "ProviderRegistry":
        """Return the default registry with all built-in providers."""
        from .providers.loom import LoomProvider
        from .providers.vimeo import VimeoProvider
        from .providers.zoom import ZoomProvider
        from .providers.dropbox import DropboxProvider
        from .providers.wistia import WistiaProvider
        from .providers.vidyard import VidyardProvider
        from .providers.brightcove import BrightcoveProvider
        from .providers.sproutvideo import SproutVideoProvider
        from .providers.jwplayer import JWPlayerProvider
        from .providers.vmaker import VmakerProvider
        from .providers.social import (
            RumbleProvider,
            TwitchProvider,
            FacebookProvider,
            LinkedInProvider,
            TwitterProvider,
            RiversideProvider,
            StreamYardProvider,
        )
        from .providers.bunny import BunnyStreamProvider
        from .providers.cloudflare_stream import CloudflareStreamProvider
        from .providers.hubspot import HubSpotVideoProvider
        from .providers.s3 import S3Provider
        from .providers.hls import HLSProvider, DASHProvider
        from .providers.direct import DirectFileProvider
        from .providers.generic import GenericProvider

        # Order matters: more specific providers before generic ones
        return cls([
            LoomProvider(),
            VimeoProvider(),
            ZoomProvider(),
            DropboxProvider(),
            WistiaProvider(),
            VidyardProvider(),
            BrightcoveProvider(),
            SproutVideoProvider(),
            JWPlayerProvider(),
            RumbleProvider(),
            TwitchProvider(),
            FacebookProvider(),
            LinkedInProvider(),
            TwitterProvider(),
            RiversideProvider(),
            StreamYardProvider(),
            VmakerProvider(),
            BunnyStreamProvider(),
            CloudflareStreamProvider(),
            HubSpotVideoProvider(),
            S3Provider(),
            HLSProvider(),
            DASHProvider(),
            DirectFileProvider(),
            GenericProvider(),  # must be last
        ])
