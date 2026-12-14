#!/bin/bash
set -euo pipefail

echo "=================================================="
echo "  EvoNet-Studio Setup (vietnamese-ai v31.3.0)"
echo "=================================================="

ACCEL=""
INSTALL_ENTERPRISE=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        --gpu)
            ACCEL="cuda"
            shift
            ;;
        --accel)
            if [[ $# -lt 2 ]]; then
                echo "[!] --accel requires a value: auto|cpu|cuda|rocm|mps|xpu|tpu"
                exit 1
            fi
            ACCEL="$2"
            shift 2
            ;;
        --accel=*)
            ACCEL="${1#*=}"
            shift
            ;;
        --enterprise)
            INSTALL_ENTERPRISE=true
            shift
            ;;
        -h|--help)
            echo "Usage: ./setup.sh [--accel auto|cpu|cuda|rocm|mps|xpu|tpu] [--gpu] [--enterprise]"
            echo "  --gpu          Backwards-compatible alias for --accel cuda"
            echo "  --accel auto   Auto-detect NVIDIA CUDA, AMD ROCm, Apple Silicon MPS, Intel XPU, Google TPU, or CPU"
            echo "  --enterprise   Install Enterprise packaging dependencies"
            exit 0
            ;;
        *)
            echo "[!] Unknown argument: $1"
            exit 1
            ;;
    esac
done

detect_accel() {
    if [[ -e /dev/accel0 ]] || [[ "${PJRT_DEVICE:-}" == "TPU" ]] || [[ -n "${TPU_NAME:-}" ]]; then
        echo "tpu"
        return
    fi
    if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi -L >/dev/null 2>&1; then
        echo "cuda"
        return
    fi
    if command -v rocm-smi >/dev/null 2>&1 && rocm-smi --showid >/dev/null 2>&1; then
        echo "rocm"
        return
    fi
    if [[ -d /sys/class/drm ]]; then
        for vfile in /sys/class/drm/card*/device/vendor; do
            if [[ -f "$vfile" ]] && grep -qi "0x1002" "$vfile" 2>/dev/null; then
                echo "rocm"
                return
            fi
        done
    fi
    if [[ "$(uname -s)" == "Darwin" ]] && [[ "$(uname -m)" == "arm64" ]]; then
        echo "mps"
        return
    fi
    if command -v xpu-smi >/dev/null 2>&1 && xpu-smi discovery >/dev/null 2>&1; then
        echo "xpu"
        return
    fi
    echo "cpu"
}

if [[ "$ACCEL" == "auto" ]]; then
    ACCEL="$(detect_accel)"
    echo "[*] Auto-detected accelerator profile: $ACCEL"
fi

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "[*] Virtual environment created."
fi

# shellcheck disable=SC1091
source venv/bin/activate

mkdir -p tmp_pip
export TMPDIR="$(pwd)/tmp_pip"

echo "[*] Upgrading pip..."
pip install --no-cache-dir --upgrade pip

echo "[*] Installing EvoNet-Studio Core + vietnamese-ai v31.3.0..."
pip install --no-cache-dir -r requirements.txt

case "$ACCEL" in
    ""|"cpu")
        echo "[*] Core CPU/Edge stack installed (no vendor GPU wheel required)."
        ;;
    "cuda")
        echo "[*] Installing NVIDIA CUDA GPU/DL Acceleration stack..."
        pip install --no-cache-dir -r requirements-gpu.txt
        ;;
    "rocm")
        echo "[*] Installing AMD ROCm / HIP Acceleration stack..."
        pip install --no-cache-dir -r requirements-rocm.txt
        ;;
    "mps")
        echo "[*] Installing Apple Silicon Metal / MPS + MLX Acceleration stack..."
        pip install --no-cache-dir -r requirements-mps.txt
        ;;
    "xpu")
        echo "[*] Installing Intel XPU Acceleration stack..."
        pip install --no-cache-dir -r requirements-xpu.txt
        ;;
    "tpu")
        echo "[*] Installing Google Cloud TPU (PyTorch/XLA) Acceleration stack..."
        pip install --no-cache-dir -r requirements-tpu.txt
        ;;
    *)
        echo "[!] Unsupported --accel value: '$ACCEL'. Expected: auto|cpu|cuda|rocm|mps|xpu|tpu"
        rm -rf tmp_pip
        exit 1
        ;;
esac

if [ "$INSTALL_ENTERPRISE" = true ]; then
    echo "[*] Installing Enterprise Packaging dependencies..."
    pip install --no-cache-dir -r requirements-enterprise.txt
fi

rm -rf tmp_pip

python -c "import vietnamese_ai; print('[*] Verified vietnamese-ai version:', vietnamese_ai.__version__)"
python -c "from evonet_studio.core.hardware import detect_accelerator_topology; t = detect_accelerator_topology(); print('[*] Detected Accelerator HAL:', t.primary_backend.value, f'({t.device_count} device(s))')"

echo ""
echo "Setup complete! Run EvoNet-Studio with:"
echo "  source venv/bin/activate"
echo "  python app.py"
