#!/usr/bin/env python3
"""
Universal Video Downloader — CLI entry point.

Usage:
    python download_video.py <URL> [options]

Examples:
    python download_video.py https://www.loom.com/share/abc123
    python download_video.py https://vimeo.com/123456789 --quality 720p
    python download_video.py https://example.com/video.mp4 -o ~/Downloads
    python download_video.py https://stream.example.com/video.m3u8 --cookies cookies.txt
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from video_downloader import DownloadOptions, ProviderRegistry, download


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="download_video",
        description="Download videos from Loom, Vimeo, Zoom, Dropbox, Wistia, Vidyard, "
                    "Brightcove, SproutVideo, JW Player, Rumble, Twitch, Facebook, LinkedIn, "
                    "Twitter/X, Riverside, StreamYard, Bunny Stream, Cloudflare Stream, "
                    "HubSpot Video, direct MP4/WebM/MOV, HLS, DASH, S3, and generic pages.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("url", nargs="?", help="Video URL to download")
    p.add_argument(
        "-o", "--output-dir",
        default=".",
        metavar="DIR",
        help="Directory to save the downloaded video (default: current directory)",
    )
    p.add_argument(
        "-f", "--filename",
        default=None,
        metavar="NAME",
        help="Output filename (without extension). Defaults to the video title.",
    )
    p.add_argument(
        "-q", "--quality",
        default="best",
        metavar="QUALITY",
        help="Video quality: best, worst, or e.g. 720p (default: best)",
    )
    p.add_argument(
        "--cookies",
        default=None,
        metavar="FILE",
        help="Netscape cookies.txt file for authenticated downloads",
    )
    p.add_argument(
        "--timeout",
        type=int,
        default=30,
        metavar="SECONDS",
        help="Request timeout in seconds (default: 30)",
    )
    p.add_argument(
        "--retries",
        type=int,
        default=3,
        metavar="N",
        help="Number of download retries (default: 3)",
    )
    p.add_argument(
        "--header",
        action="append",
        metavar="NAME:VALUE",
        dest="headers",
        help="Add a custom HTTP header (can be repeated)",
    )
    p.add_argument(
        "--list-providers",
        action="store_true",
        help="List all supported providers and exit",
    )
    return p


def parse_headers(raw: list[str] | None) -> dict:
    if not raw:
        return {}
    headers = {}
    for h in raw:
        if ":" in h:
            k, v = h.split(":", 1)
            headers[k.strip()] = v.strip()
    return headers


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.url and not args.list_providers:
        print("Use the web UI:  ./run.sh", file=sys.stderr)
        print("  Opens http://127.0.0.1:8765/ — enter URL in the browser.", file=sys.stderr)
        parser.print_help()
        return 1

    if args.list_providers:
        registry = ProviderRegistry.default()
        print("Supported providers (in detection order):")
        for p in registry._providers:
            print(f"  • {p.name}")
        return 0

    options = DownloadOptions(
        output_dir=Path(args.output_dir).expanduser().resolve(),
        filename=args.filename,
        quality=args.quality,
        cookies_file=Path(args.cookies) if args.cookies else None,
        headers=parse_headers(args.headers),
        timeout=args.timeout,
        retries=args.retries,
    )

    print(f"→ Detecting provider for: {args.url}")
    registry = ProviderRegistry.default()
    provider = registry.find(args.url)

    if provider is None:
        print("✗ No provider matched this URL.", file=sys.stderr)
        return 1

    print(f"→ Provider: {provider.name}")
    result = provider.download(args.url, options)

    if result.success:
        print(f"✓ Saved to: {result.filepath}")
        return 0
    else:
        print(f"✗ Download failed [{result.provider}]: {result.error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
