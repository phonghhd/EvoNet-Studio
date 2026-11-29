#!/bin/bash
set -euo pipefail

echo "=================================================="
echo "  EvoNet-Studio Setup (vietnamese-ai v31.3.0)"
echo "=================================================="

INSTALL_GPU=false
INSTALL_ENTERPRISE=false
for arg in "$@"; do
    case "$arg" in
        --gpu) INSTALL_GPU=true ;;
        --enterprise) INSTALL_ENTERPRISE=true ;;
    esac
done

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "[*] Virtual environment created."
fi

source venv/bin/activate

mkdir -p tmp_pip
export TMPDIR="$(pwd)/tmp_pip"

echo "[*] Upgrading pip..."
pip install --no-cache-dir --upgrade pip

echo "[*] Installing EvoNet-Studio Core + vietnamese-ai v31.3.0..."
pip install --no-cache-dir -r requirements.txt

if [ "$INSTALL_GPU" = true ]; then
    echo "[*] Installing Optional GPU/DL Acceleration stack..."
    pip install --no-cache-dir -r requirements-gpu.txt
fi

if [ "$INSTALL_ENTERPRISE" = true ]; then
    echo "[*] Installing Enterprise Packaging dependencies..."
    pip install --no-cache-dir -r requirements-enterprise.txt
fi

rm -rf tmp_pip

python -c "import vietnamese_ai; print('[*] Verified vietnamese-ai version:', vietnamese_ai.__version__)"

echo ""
echo "Setup complete! Run EvoNet-Studio with:"
echo "  source venv/bin/activate"
echo "  python app.py"
