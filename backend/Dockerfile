FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/models/hf

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# Install CPU-only torch first: the default Linux wheel pulls multi-GB CUDA
# packages that this image never uses.
RUN pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 \
    && pip install -r requirements.txt

# spaCy English model for sentence segmentation (plan §12: URL wheel, not in requirements).
RUN python -m spacy download en_core_web_sm

# Pre-download the frozen DeBERTa encoder weights into the image layer (D-32).
# Failure is non-fatal: the surface+LR fallback runs without torch weights.
RUN python -c "from transformers import AutoTokenizer, AutoModel; \
    m='microsoft/deberta-v3-xsmall'; \
    AutoTokenizer.from_pretrained(m); AutoModel.from_pretrained(m)" || true

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='172.16.0.0/12'"]
