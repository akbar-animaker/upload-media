# Universal Video Downloader

Download videos from Loom, Vimeo, Zoom, Dropbox, Wistia, direct MP4/HLS, and many other hosts.

## Requirements

- **Python 3.10+** (recommended) or 3.9 with the included compatibility fix
- **ffmpeg** (for HLS/DASH merges) — install via Homebrew: `brew install ffmpeg`

## Quick start (web UI — recommended)

```bash
cd "/path/to/download (1)"
./run.sh
```

Browser opens at **http://127.0.0.1:8765/** — paste a URL, click **Download & Play**. Python saves the file to `downloads/` and the page plays it locally.

## CLI (optional)

```bash
./run.sh "https://www.loom.com/share/YOUR_ID" -o ~/Downloads
./run.sh --list-providers
```

## Usage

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
