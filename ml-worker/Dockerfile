FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/worker/.cache/huggingface \
    EASYOCR_MODULE_PATH=/home/worker/.cache/easyocr

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir \
    torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt \
    && pip check

RUN useradd --create-home --uid 10001 worker \
    && mkdir -p /home/worker/.cache \
    && chown -R worker:worker /home/worker

COPY --chown=worker:worker app ./app

USER worker

CMD ["python", "-m", "app.main"]