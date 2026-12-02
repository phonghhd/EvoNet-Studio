# EvoNet-Studio Pro v2 (Open-Source — Lightweight CPU/Edge default, optional CUDA GPU)
# Build CPU/Edge: docker build -t evonet-studio:latest .
# Build CUDA GPU: docker build --build-arg BASE_IMAGE=pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime --build-arg INSTALL_GPU=true -t evonet-studio:gpu .
ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV EVONET_HOST="0.0.0.0"
ENV EVONET_PORT="7860"

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    wget \
    gcc \
    g++ \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-gpu.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Optional: pass --build-arg INSTALL_GPU=true to include full CUDA DL/vLLM stack
ARG INSTALL_GPU=false
RUN if [ "$INSTALL_GPU" = "true" ]; then pip install --no-cache-dir -r requirements-gpu.txt; fi

COPY . .

# 7860: EvoNet-Studio Native Web UI
# 8000: EvoNetGateway Inference API Server
EXPOSE 7860
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=4)" || exit 1

CMD ["python", "app.py", "--host", "0.0.0.0", "--port", "7860"]
