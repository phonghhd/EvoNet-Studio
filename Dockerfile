FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime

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

CMD ["python", "app.py", "--host", "0.0.0.0", "--port", "7860"]
