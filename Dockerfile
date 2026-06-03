# Universal Video Downloader — container image
FROM python:3.12-slim

# ffmpeg is required for HLS/DASH merges (Loom, Vimeo, Zoom, etc.)
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first for better layer caching
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# App source
COPY video_downloader/ ./video_downloader/
COPY server.py download_video.py player.html ./

# Downloads + cookies are provided at runtime via mounted volumes
RUN mkdir -p /app/downloads /cookies

# Bind to all interfaces so the port can be published to the host.
# COOKIES_FILE points at the (optional) mounted cookies file used by the web UI.
ENV HOST=0.0.0.0 \
    PORT=8765 \
    COOKIES_FILE=/cookies/cookies.txt \
    PYTHONUNBUFFERED=1

EXPOSE 8765

# Default: run the web UI. Override the command to use the CLI, e.g.:
#   docker run ... universal-video-downloader \
#     python download_video.py <URL> -o /app/downloads --cookies /cookies/cookies.txt
CMD ["python", "server.py"]
