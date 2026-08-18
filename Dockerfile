FROM python:3.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 ca-certificates && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt
COPY . .
RUN mkdir -p /app/data
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 CMD python -c "import shutil; assert shutil.which('ffmpeg') and shutil.which('ffprobe')" || exit 1
CMD ["python", "-m", "app.main", "run"]
