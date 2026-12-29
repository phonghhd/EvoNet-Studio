# EvoNet-Studio Pro v2 (Open-Source — Multi-Stage Lightweight CPU/Edge default, optional CUDA/ROCm/XPU/TPU, Non-Root UID 1000)
# Build CPU/Edge: docker build -t evonet-studio:latest .
# Build CUDA GPU: docker build --build-arg BASE_IMAGE=pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime --build-arg ACCEL_TARGET=cuda -t evonet-studio:cuda .
# Build AMD ROCm: docker build -f deploy/docker/Dockerfile.rocm -t evonet-studio:rocm .
ARG BASE_IMAGE=python:3.12.9-slim-bookworm
FROM ${BASE_IMAGE} AS builder

WORKDIR /src

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

ARG INSTALL_GPU=false
ARG ACCEL_TARGET=cpu

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-gpu.txt requirements-rocm.txt requirements-xpu.txt requirements-tpu.txt ./
RUN grep -vE '^\s*(pytest|#|$)' requirements.txt > /tmp/requirements-runtime.txt && \
    TARGET="${ACCEL_TARGET}"; \
    if [ "${INSTALL_GPU}" = "true" ] && [ "${TARGET}" = "cpu" ]; then TARGET="cuda"; fi; \
    python3 -m pip install --no-cache-dir --upgrade pip wheel && \
    python3 -m pip wheel --no-cache-dir --wheel-dir /wheels -r /tmp/requirements-runtime.txt && \
    case "${TARGET}" in \
        cuda) python3 -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements-gpu.txt ;; \
        rocm) python3 -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements-rocm.txt ;; \
        xpu)  python3 -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements-xpu.txt ;; \
        tpu)  python3 -m pip wheel --no-cache-dir --wheel-dir /wheels -r requirements-tpu.txt ;; \
        *)    true ;; \
    esac

FROM ${BASE_IMAGE} AS runtime

WORKDIR /app

ENV PYTHONUNBUFFERED=1
ENV EVONET_HOST="0.0.0.0"
ENV EVONET_PORT="7860"
ENV EVONET_DATA_DIR="/app/data"
ENV EVONET_STRICT_PRODUCTION="true"

ARG INSTALL_GPU=false
ARG ACCEL_TARGET=cpu

COPY --from=builder /wheels /tmp/wheels
COPY --from=builder /tmp/requirements-runtime.txt /tmp/requirements-runtime.txt
COPY requirements-gpu.txt requirements-rocm.txt requirements-xpu.txt requirements-tpu.txt /tmp/

RUN apt-get update && \
    apt-get upgrade -y --no-install-recommends && \
    rm -rf /var/lib/apt/lists/* && \
    python3 -m pip install --no-cache-dir --upgrade pip "setuptools>=78.1.1" wheel && \
    rm -rf /usr/local/lib/python3.12/ensurepip && \
    TARGET="${ACCEL_TARGET}"; \
    if [ "${INSTALL_GPU}" = "true" ] && [ "${TARGET}" = "cpu" ]; then TARGET="cuda"; fi; \
    python3 -m pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-runtime.txt && \
    case "${TARGET}" in \
        cuda) python3 -m pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-gpu.txt ;; \
        rocm) python3 -m pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-rocm.txt ;; \
        xpu)  python3 -m pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-xpu.txt ;; \
        tpu)  python3 -m pip install --no-cache-dir --no-index --find-links=/tmp/wheels -r /tmp/requirements-tpu.txt ;; \
        *)    true ;; \
    esac && \
    rm -rf /tmp/wheels /tmp/requirements-runtime.txt /tmp/requirements-*.txt

RUN (getent group 1000 >/dev/null || groupadd -g 1000 evonet) && \
    (id -u 1000 >/dev/null 2>&1 || useradd -m -u 1000 -g 1000 -s /usr/sbin/nologin evonet) && \
    mkdir -p /app/data /app/outputs && \
    chown -R 1000:1000 /app

COPY --chown=1000:1000 . /app

# Fail-closed build-time guard: OSS image MUST NEVER ship proprietary Enterprise source
RUN test ! -e /app/app_enterprise.py && test ! -d /app/evonet_studio/enterprise

USER 1000:1000

# 7860: EvoNet-Studio Native Web UI
# 8000: EvoNetGateway Inference API Server
EXPOSE 7860
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health', timeout=4)" || exit 1

CMD ["python", "app.py", "--host", "0.0.0.0", "--port", "7860"]
