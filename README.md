# upload-media

Universal video downloader with a local web UI — paste a URL, download via Python, play from your machine.

Supports Loom, Vimeo, Zoom, Dropbox, Wistia, Vidyard, Brightcove, JW Player, Rumble, Twitch, Facebook, LinkedIn, Twitter/X, Riverside, StreamYard, Vmaker, direct MP4/HLS, and more.

## Requirements

- **Python 3.10+** (recommended) or 3.9 with the included compatibility fix
- **ffmpeg** (for HLS/DASH merges) — `brew install ffmpeg`

## Quick start (web UI — recommended)

```bash
git clone https://github.com/akbar-animaker/upload-media.git
cd upload-media
./run.sh
```

Browser opens at **http://127.0.0.1:8765/** — paste a URL, click **Download & Play**. Files save to `downloads/` and play locally.

## Run with Docker

```bash
git clone https://github.com/akbar-animaker/upload-media.git
cd upload-media

# Optional: enable private/login-gated videos (see "Cookies" below)
cp cookies.example.txt cookies.txt   # then paste your exported cookies in

docker compose up --build
```

Open **http://localhost:8765** — paste a URL and download. Files land in `./downloads/` on your host (mounted into the container). ffmpeg is included in the image.

Run the CLI inside the same image:

```bash
docker compose run --rm downloader \
  python download_video.py "https://www.loom.com/share/YOUR_ID" \
  -o /app/downloads --cookies /cookies/cookies.txt
```

### Cookies (private / authenticated videos)

To download videos behind a login (private Zoom recordings, gated Vimeo, logged-in Twitter/X, LinkedIn, etc.), supply a Netscape-format `cookies.txt`:

1. `cp cookies.example.txt cookies.txt`
2. Export your real cookies into `cookies.txt` from a logged-in browser session — e.g. the "Get cookies.txt LOCALLY" browser extension, or `yt-dlp --cookies-from-browser chrome --cookies cookies.txt <url>`.
3. Run normally. Docker Compose mounts `cookies.txt` (read-only) and both the web UI and CLI pick it up automatically.

> `cookies.txt` is gitignored — it grants access to your logged-in accounts, so keep it private and never commit it. An empty cookie file is fine for public videos.

The web server reads cookies from the path in the `COOKIES_FILE` env var (default `/cookies/cookies.txt` in Docker). Without Docker, set it yourself: `COOKIES_FILE=cookies.txt python server.py`.

## CLI (optional)

```bash
./run.sh "https://www.loom.com/share/YOUR_ID" -o ~/Downloads
./run.sh --list-providers
```

## Options

```bash
python download_video.py <URL> [options]

  -o, --output-dir DIR   Save directory (default: current directory)
  -f, --filename NAME    Output filename without extension
  -q, --quality QUALITY  best | worst | 720p (default: best)
  --cookies FILE         Netscape cookies.txt for authenticated URLs
  --list-providers       Show all supported providers
```

## Troubleshooting

| Problem | Fix |
|--------|-----|
| `ModuleNotFoundError: requests` or `yt_dlp` | Run `pip install -r requirements.txt` inside your venv |
| `pyenv: shell integration not enabled` | Use `pyenv local 3.10.12` in this folder, or `python3.10` directly |
| HLS download fails | Install ffmpeg: `brew install ffmpeg` |

## License

MIT — see [LICENSE](LICENSE).
