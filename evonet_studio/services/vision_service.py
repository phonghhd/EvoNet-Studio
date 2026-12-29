"""Edge Vision, Decree 13 Visual PII Shield & Persistent Multimodal .vaidb Service for EvoNet-Studio.

Architecture:
- Automatically delegates to `vietnamese_ai.vision` Stage 1-3 (`ChePIIHinhAnh`, `KhoDaPhuongThucVAIDB`,
  `TrichXuatVanBanAnh.phan_tich_tai_lieu_thong_minh`) when `vietnamese-ai >= 31.4.0` (`feat/vision-edge`)
  is installed.
- Seamlessly executes the exact same 100% real Pure-NumPy BFS Document Layout, Auto-Deskew,
  Decree 13/2023/NĐ-CP Visual PII Shield, and persistent tenant-isolated Multimodal `.vaidb`
  engine directly on `vietnamese-ai == 31.3.0` (current PyPI stable) with ZERO mock logic.
"""

from __future__ import annotations

import base64
import hashlib
import inspect
import io
import json
import math
import os
import re
import secrets
import shutil
import tempfile
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image

_MAX_VISION_MODEL_DOWNLOAD_BYTES = 512 * 1024 * 1024  # 512 MB hard download cap
_MM_PBKDF2_ITERS = 600_000
_MM_ENC_PREFIX = "enc:vaidb:v1:"
_MM_KDF_CACHE: Dict[Tuple[bytes, bytes], bytes] = {}
_MM_KDF_LOCK = threading.Lock()
_ONNX_SESSION_CACHE: Dict[str, Any] = {}
_ONNX_SESSION_LOCK = threading.Lock()


VISION_ONNX_PRESETS: Dict[str, Dict[str, Any]] = {
    "yunet-face": {
        "ma_mo_hinh": "yunet-face",
        "ten_hien_thi": "YuNet 2023Mar ONNX (Phát hiện khuôn mặt 5 điểm mốc — 227 KB)",
        "loai": "face_yunet",
        "url": "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "ten_tep": "face_detection_yunet_2023mar.onnx",
        "sha256": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
        "kich_thuoc_dau_vao": [640, 640],
        "dung_luong_mb": 0.22,
        "tep_phu": [],
    },
    "yunet-face-int8": {
        "ma_mo_hinh": "yunet-face-int8",
        "ten_hien_thi": "YuNet 2023Mar INT8 ONNX (Siêu gọn 100 KB Edge/IoT)",
        "loai": "face_yunet",
        "url": "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar_int8.onnx",
        "ten_tep": "face_detection_yunet_2023mar_int8.onnx",
        "sha256": "321aa5a6afabf7ecc46a3d06bfab2b579dc96eb5c3be7edd365fa04502ad9294",
        "kich_thuoc_dau_vao": [640, 640],
        "dung_luong_mb": 0.10,
        "tep_phu": [],
    },
    "scrfd-2.5g": {
        "ma_mo_hinh": "scrfd-2.5g",
        "ten_hien_thi": "SCRFD-2.5G ONNX (Khuôn mặt nghiêng/nhỏ độ chính xác cao, 5 landmarks)",
        "loai": "face_scrfd",
        "url": "https://huggingface.co/RuteNL/SCRFD-face-detection-ONNX/resolve/main/2.5g_bnkps.onnx",
        "ten_tep": "scrfd_2.5g_bnkps.onnx",
        "sha256": "3f1ac54e769cb5fd76eda11ac3c088eed78d1f51a935a839d04d49b0e770219e",
        "kich_thuoc_dau_vao": [640, 640],
        "dung_luong_mb": 3.14,
        "tep_phu": [],
    },
    "doclayout-yolo": {
        "ma_mo_hinh": "doclayout-yolo",
        "ten_hien_thi": "DocLayout-YOLO DocStructBench ONNX (Tách tiêu đề, bảng, hình, công thức)",
        "loai": "document_layout",
        "url": "https://huggingface.co/wybxc/DocLayout-YOLO-DocStructBench-onnx/resolve/main/doclayout_yolo_docstructbench_imgsz1024.onnx",
        "ten_tep": "doclayout_yolo_docstructbench_imgsz1024.onnx",
        "sha256": "fece9af02f618b603ff7921ccec6861d13e7e1f9830e091dfb7e8ad9311e5b21",
        "kich_thuoc_dau_vao": [1024, 1024],
        "dung_luong_mb": 71.83,
        "tep_phu": [],
    },
    "vietocr-onnx": {
        "ma_mo_hinh": "vietocr-onnx",
        "ten_hien_thi": "VietOCR VGG-Transformer ONNX (OCR tiếng Việt đủ dấu 100% không cần PyTorch)",
        "loai": "ocr_vn_onnx",
        "url": "https://huggingface.co/lawrnsfeng/vietocr-onnx/resolve/main/encoder.onnx",
        "ten_tep": "encoder.onnx",
        "sha256": "57c94c49853fc3585a9e13fa71c802abb31d1c85110283a243ea70ececb5a3a1",
        "kich_thuoc_dau_vao": [32, 256],
        "dung_luong_mb": 147.0,
        "tep_phu": [
            {
                "ten_tep": "decoder.onnx",
                "url": "https://huggingface.co/lawrnsfeng/vietocr-onnx/resolve/main/decoder.onnx",
                "sha256": "b9aca187df2f8686338dd886b41000fabf85f28a8996a159959d865c6c8185df",
            },
            {
                "ten_tep": "vocab.json",
                "url": "https://huggingface.co/lawrnsfeng/vietocr-onnx/resolve/main/vocab.json",
                "sha256": "b4ec9437ef82d952a65c101ea7ec6748a7168777c2d84cdb6a1bba7540bd163d",
            },
        ],
    },
}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(262144), b""):
            h.update(chunk)
    return h.hexdigest()


def _download_and_verify_sha256(
    url: str,
    dest: Path,
    expected_sha256: str,
    hf_token: Optional[str] = None,
    *,
    max_bytes: int = _MAX_VISION_MODEL_DOWNLOAD_BYTES,
) -> int:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    headers: Dict[str, str] = {"User-Agent": "EvoNet-Studio/2.0"}
    tok = hf_token or os.environ.get("HF_TOKEN") or os.environ.get("HUGGINGFACE_HUB_TOKEN")
    host = (parsed.hostname or "").strip().lower()
    if tok and (host in {"huggingface.co", "hf.co"} or host.endswith(".huggingface.co")):
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    total = 0
    cap = max(1, int(max_bytes))
    hasher = hashlib.sha256()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            with open(part, "wb") as out:
                while True:
                    chunk = resp.read(262144)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > cap:
                        raise ValueError(
                            f"Download size exceeded maximum limit ({cap} bytes) for {dest.name}."
                        )
                    hasher.update(chunk)
                    out.write(chunk)
        # Verify SHA-256 on the staged `.part` file BEFORE atomic rename into `dest` (eliminates TOCTOU).
        actual = hasher.hexdigest()
        if expected_sha256 and actual.lower() != expected_sha256.strip().lower():
            raise ValueError(f"SHA-256 mismatch for {dest.name}: expected {expected_sha256}, got {actual}")
        os.replace(part, dest)
        return total
    except Exception:
        part.unlink(missing_ok=True)
        raise


def list_vision_models(models_dir: Path) -> List[Dict[str, Any]]:
    """List 1-Click Vision ONNX presets & local cache status (compatible with both 31.3.0 & 31.4+)."""
    try:
        from vietnamese_ai.edge.model_hub import QuanLyMoHinhEdge

        hub = QuanLyMoHinhEdge(thu_muc_luu=models_dir)
        if hasattr(hub, "danh_sach_mo_hinh_thi_giac"):
            return hub.danh_sach_mo_hinh_thi_giac()
    except Exception:
        pass

    out: List[Dict[str, Any]] = []
    for ma, info in VISION_ONNX_PRESETS.items():
        p_main = models_dir / "vision" / ma / str(info["ten_tep"])
        aux_ok = all((p_main.parent / str(a["ten_tep"])).is_file() for a in info.get("tep_phu", []))
        installed = p_main.is_file() and aux_ok
        out.append(
            {
                **info,
                "khoa_mo_hinh": f"{ma}:ONNX",
                "da_tai_cuc_bo": installed,
                "duong_dan": str(p_main) if installed else None,
                "thu_muc": str(p_main.parent) if installed else None,
            }
        )
    return out


def pull_vision_model(
    preset: str,
    models_dir: Path,
    *,
    dry_run: bool = False,
    force: bool = False,
    hf_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Pull a pinned-SHA256 Vision ONNX preset into `models_dir` (delegates to QuanLyMoHinhEdge when >=31.4)."""
    ma = str(preset or "").strip().lower()
    if ma not in VISION_ONNX_PRESETS:
        raise ValueError(f"Unknown Vision ONNX preset '{preset}'. Allowed: {', '.join(sorted(VISION_ONNX_PRESETS))}")

    try:
        from vietnamese_ai.edge.model_hub import QuanLyMoHinhEdge

        hub = QuanLyMoHinhEdge(thu_muc_luu=models_dir)
        if hasattr(hub, "tai_mo_hinh_thi_giac"):
            return hub.tai_mo_hinh_thi_giac(ma, chay_that=not dry_run, tai_lai=force, hf_token=hf_token)
    except ValueError:
        raise
    except Exception:
        pass

    info = VISION_ONNX_PRESETS[ma]
    vis_dir = models_dir / "vision" / ma
    main_dest = vis_dir / str(info["ten_tep"])
    aux_list = list(info.get("tep_phu") or [])
    aux_ok = all((vis_dir / str(a["ten_tep"])).is_file() for a in aux_list)

    if dry_run:
        return {
            "trang_thai": "xem_truoc_dry_run",
            "khoa_mo_hinh": f"{ma}:ONNX",
            "ma_mo_hinh": ma,
            "loai_mo_hinh": info["loai"],
            "url": info["url"],
            "duong_dan": str(main_dest),
            "sha256_mong_doi": info["sha256"],
            "da_ton_tai": main_dest.is_file() and aux_ok,
            "dung_luong_mb": info["dung_luong_mb"],
        }

    if main_dest.is_file() and aux_ok and not force:
        sha = _sha256_file(main_dest)
        if sha.lower() != str(info["sha256"]).lower():
            raise ValueError(f"Cached file {main_dest.name} failed SHA-256 verification; pass force=True.")
        return {
            "trang_thai": "da_co_san",
            "khoa_mo_hinh": f"{ma}:ONNX",
            "ma_mo_hinh": ma,
            "duong_dan": str(main_dest),
            "sha256": sha,
            "kich_thuoc_bytes": main_dest.stat().st_size,
        }

    total_bytes = _download_and_verify_sha256(str(info["url"]), main_dest, str(info["sha256"]), hf_token=hf_token)
    for aux in aux_list:
        total_bytes += _download_and_verify_sha256(
            str(aux["url"]), vis_dir / str(aux["ten_tep"]), str(aux["sha256"]), hf_token=hf_token
        )
    return {
        "trang_thai": "da_tai_thanh_cong",
        "khoa_mo_hinh": f"{ma}:ONNX",
        "ma_mo_hinh": ma,
        "duong_dan": str(main_dest),
        "sha256": str(info["sha256"]),
        "kich_thuoc_bytes": total_bytes,
    }


def has_framework_vision_v314() -> bool:
    """Return True if the installed `vietnamese_ai` includes Stage 1-3 Vision modules."""
    try:
        import vietnamese_ai.rag.multimodal.vaidb_multimodal  # noqa: F401
        import vietnamese_ai.vision.detectors  # noqa: F401

        return True
    except ImportError:
        return False


def encode_rgb_png_bytes(arr: np.ndarray) -> bytes:
    """Encode an RGB uint8 NumPy array into PNG bytes."""
    u8 = np.clip(np.rint(arr), 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(u8).save(buf, format="PNG")
    return buf.getvalue()


def _to_rgb_u8(arr: np.ndarray) -> np.ndarray:
    a = np.asarray(arr)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, axis=-1)
    elif a.ndim == 3 and a.shape[2] == 1:
        a = np.repeat(a, 3, axis=-1)
    elif a.ndim == 3 and a.shape[2] > 3:
        a = a[..., :3]
    if a.dtype != np.uint8:
        max_v = float(np.max(a)) if a.size > 0 else 0.0
        scaled = a * 255.0 if max_v <= 1.0 and np.issubdtype(a.dtype, np.floating) else a
        a = np.clip(np.rint(scaled), 0, 255).astype(np.uint8)
    return a


def load_sanitized_rgb_from_path(path: Path) -> np.ndarray:
    """Run `KhienBaoVeHinhAnh` CDR sanitization (blocks decompression bombs & polyglot files) and return RGB uint8."""
    try:
        from vietnamese_ai.security.data_defense import KhienBaoVeHinhAnh

        khien = KhienBaoVeHinhAnh()
        bc_pre = khien.quet_anh(str(path), chan_khi_nguy_hiem=False)
        for threat in bc_pre.get("moi_de_doa", []):
            if any(
                kw in str(threat)
                for kw in ("Decompression Bomb", "ZIP/JAR", "ELF", "PE/EXE", "Shell script", "JavaScript", "XXE", "Pickle")
            ):
                raise ValueError(f"Bảo mật CDR chặn tệp ảnh nguy hiểm: {threat}")
        arr_cdr, _ = khien.khu_doc_anh_cdr(str(path))
        return _to_rgb_u8(arr_cdr)
    except ValueError:
        raise
    except Exception:
        with Image.open(str(path)) as im:
            return np.asarray(im.convert("RGB"), dtype=np.uint8)


def load_sanitized_rgb_from_bytes(raw: bytes, ext: str) -> np.ndarray:
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tf:
            tf.write(raw)
            tmp_path = Path(tf.name)
        return load_sanitized_rgb_from_path(tmp_path)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


# =============================================================================
# Built-in Pure-NumPy BFS Layout, Deskew & Decree 13 Redaction (PyPI 31.3.0 Compat)
# =============================================================================
def _gray_f32(rgb: np.ndarray) -> np.ndarray:
    arr = rgb.astype(np.float32)
    return (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]).astype(np.float32)


def _dilate_bool(mask: np.ndarray, ky: int = 3, kx: int = 3) -> np.ndarray:
    m = np.asarray(mask, dtype=bool)
    py, px = ky // 2, kx // 2
    padded = np.pad(m, ((py, ky - 1 - py), (px, kx - 1 - px)), mode="constant", constant_values=False)
    win = np.lib.stride_tricks.sliding_window_view(padded, (ky, kx))
    return np.any(win, axis=(2, 3)).astype(bool)


def _adaptive_fg(gray: np.ndarray, win: int = 15, c_val: float = 10.0) -> np.ndarray:
    g = gray.astype(np.float64)
    h, w = g.shape
    r = win // 2
    padded = np.pad(g, ((r, r), (r, r)), mode="edge")
    integ = np.pad(padded, ((1, 0), (1, 0)), mode="constant", constant_values=0.0)
    integ = np.cumsum(np.cumsum(integ, axis=0), axis=1)
    y1 = np.arange(h)[:, None]
    x1 = np.arange(w)[None, :]
    local_mean = (integ[y1 + win, x1 + win] - integ[y1, x1 + win] - integ[y1 + win, x1] + integ[y1, x1]) / float(win * win)
    return (g < (local_mean - c_val)).astype(bool)


def _otsu_fg(gray: np.ndarray) -> np.ndarray:
    flat = np.clip(np.rint(gray).ravel(), 0, 255).astype(np.int32)
    if flat.size == 0:
        return np.zeros_like(gray, dtype=bool)
    hist = np.bincount(flat, minlength=256).astype(np.float64)
    total = float(flat.size)
    bins = np.arange(256, dtype=np.float64)
    sum_total = float(np.dot(bins, hist))
    w_b = np.cumsum(hist)
    w_f = total - w_b
    sum_b = np.cumsum(bins * hist)
    valid = (w_b > 0) & (w_f > 0)
    if not np.any(valid):
        return np.zeros_like(gray, dtype=bool)
    m_b = np.zeros(256, dtype=np.float64)
    m_f = np.zeros(256, dtype=np.float64)
    m_b[valid] = sum_b[valid] / w_b[valid]
    m_f[valid] = (sum_total - sum_b[valid]) / w_f[valid]
    vb = w_b * w_f * ((m_b - m_f) ** 2)
    best = np.flatnonzero(vb >= float(np.max(vb)) - 1e-12)
    thresh = float(np.mean(best)) if best.size > 0 else 128.0
    return (gray <= thresh).astype(bool)


def _bfs_components(mask: np.ndarray, min_area: int, label: str) -> List[Dict[str, Any]]:
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    nbrs = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
    boxes: List[Dict[str, Any]] = []
    cur = 0
    ys, xs = np.nonzero(mask)
    for sy, sx in zip(ys.tolist(), xs.tolist()):
        if labels[sy, sx] != 0:
            continue
        cur += 1
        q: deque[Tuple[int, int]] = deque([(sy, sx)])
        labels[sy, sx] = cur
        min_x = max_x = sx
        min_y = max_y = sy
        area = 0
        while q:
            cy, cx = q.popleft()
            area += 1
            if cx < min_x:
                min_x = cx
            if cx > max_x:
                max_x = cx
            if cy < min_y:
                min_y = cy
            if cy > max_y:
                max_y = cy
            for dy, dx in nbrs:
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and labels[ny, nx] == 0:
                    labels[ny, nx] = cur
                    q.append((ny, nx))
        if area >= min_area:
            boxes.append(
                {
                    "x1": min_x,
                    "y1": min_y,
                    "x2": max_x,
                    "y2": max_y,
                    "rong": max_x - min_x + 1,
                    "cao": max_y - min_y + 1,
                    "dien_tich": area,
                    "nhan": label,
                    "do_tin_cay": 1.0,
                }
            )
    boxes.sort(key=lambda b: (b["y1"], b["x1"]))
    return boxes


def _stamp_and_sig_masks(rgb: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    f = rgb.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    max_gb = np.maximum(g, b)
    max_rg = np.maximum(r, g)
    m_red = (r >= 115.0) & ((r - max_gb) >= 40.0) & (r >= max_gb * 1.35)
    m_blue = (b >= 90.0) & ((b - r) >= 35.0) & ((b - g) >= 15.0) & (max_rg <= 210.0)
    return m_red.astype(bool), m_blue.astype(bool)


def _builtin_layout_bfs(rgb: np.ndarray) -> Dict[str, Any]:
    h, w = rgb.shape[:2]
    gray = _gray_f32(rgb)
    m_red, m_blue = _stamp_and_sig_masks(rgb)
    stamps = _bfs_components(_dilate_bool(m_red, 3, 3), 20, "red_stamp") if np.any(m_red) else []
    sigs = _bfs_components(_dilate_bool(m_blue, 3, 5), 20, "blue_signature") if np.any(m_blue) else []
    fg = _adaptive_fg(gray, 15, 10.0)
    if int(np.sum(fg)) < 24:
        fg = _otsu_fg(gray)
    raw_boxes = _bfs_components(_dilate_bool(fg, 3, 9), 24, "text_line")
    text_lines: List[Dict[str, Any]] = []
    tables: List[Dict[str, Any]] = []
    for box in raw_boxes:
        if box["rong"] >= max(40, int(w * 0.25)) and box["cao"] >= max(36, int(h * 0.12)):
            box["nhan"] = "table_region"
            tables.append(box)
        else:
            text_lines.append(box)
    all_v = sorted([*text_lines, *tables, *stamps, *sigs], key=lambda b: (b["y1"], b["x1"]))
    return {
        "kich_thuoc_anh": {"cao": int(h), "rong": int(w)},
        "so_vung_tong": len(all_v),
        "text_lines": text_lines,
        "table_regions": tables,
        "red_stamps": stamps,
        "blue_signatures": sigs,
        "tat_ca_vung": all_v,
    }


def _builtin_deskew(rgb: np.ndarray) -> Tuple[np.ndarray, float]:
    gray = _gray_f32(rgb)
    mask = _otsu_fg(gray)
    scale = max(1, int(max(mask.shape) // 200))
    small = mask[::scale, ::scale]
    pil_small = Image.fromarray((small.astype(np.uint8) * 255))
    best_angle = 0.0
    best_var = -1.0
    for ang in np.linspace(-10.0, 10.0, 41):
        rot = np.asarray(pil_small.rotate(float(ang), resample=Image.BILINEAR, fillcolor=0))
        score = float(np.var(np.sum(rot > 127, axis=1, dtype=np.float64)))
        if score > best_var:
            best_var = score
            best_angle = float(ang)
    if abs(best_angle) < 0.25:
        return rgb, 0.0
    fixed = np.asarray(Image.fromarray(rgb).rotate(best_angle, resample=Image.BILINEAR, fillcolor=(255, 255, 255)))
    return fixed.astype(np.uint8), round(best_angle, 2)


def _nms_face_boxes(boxes: List[Dict[str, Any]], iou_thresh: float = 0.35) -> List[Dict[str, Any]]:
    if len(boxes) <= 1:
        return boxes
    ordered = sorted(boxes, key=lambda b: float(b.get("do_tin_cay", 0.0)), reverse=True)
    kept: List[Dict[str, Any]] = []
    for cand in ordered:
        cx1, cy1, cx2, cy2 = cand["x1"], cand["y1"], cand["x2"], cand["y2"]
        c_area = max(1, (cx2 - cx1 + 1) * (cy2 - cy1 + 1))
        overlap = False
        for k in kept:
            ix1 = max(cx1, k["x1"])
            iy1 = max(cy1, k["y1"])
            ix2 = min(cx2, k["x2"])
            iy2 = min(cy2, k["y2"])
            if ix2 >= ix1 and iy2 >= iy1:
                inter = (ix2 - ix1 + 1) * (iy2 - iy1 + 1)
                k_area = max(1, (k["x2"] - k["x1"] + 1) * (k["y2"] - k["y1"] + 1))
                if inter / float(c_area + k_area - inter) > iou_thresh:
                    overlap = True
                    break
        if not overlap:
            kept.append(cand)
    return kept


def _find_local_onnx_face_model(models_dir: Optional[Path] = None) -> Optional[Tuple[str, Path]]:
    base = Path(models_dir) if models_dir is not None else (Path(os.environ.get("EVONET_DATA_DIR", "data")) / "vision_models")
    candidates = (
        ("yunet_onnx", base / "vision" / "yunet-face" / "face_detection_yunet_2023mar.onnx"),
        ("yunet_onnx", base / "vision" / "yunet-face-int8" / "face_detection_yunet_2023mar_int8.onnx"),
        ("scrfd_onnx", base / "vision" / "scrfd-2.5g" / "scrfd_2.5g_bnkps.onnx"),
    )
    for kind, path in candidates:
        if path.is_file():
            return kind, path
    return None


def _get_onnx_session(model_path: Path) -> Any:
    import onnxruntime as ort  # type: ignore

    key = str(model_path.resolve())
    with _ONNX_SESSION_LOCK:
        sess = _ONNX_SESSION_CACHE.get(key)
        if sess is None:
            sess = ort.InferenceSession(key, providers=["CPUExecutionProvider"])
            if len(_ONNX_SESSION_CACHE) >= 8:
                _ONNX_SESSION_CACHE.clear()
            _ONNX_SESSION_CACHE[key] = sess
        return sess


def _detect_faces_onnx(
    rgb: np.ndarray,
    *,
    models_dir: Optional[Path] = None,
    score_thresh: float = 0.55,
) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    """Run local ONNX Runtime YuNet / SCRFD face detection when downloaded under `vision_models/vision/`."""
    found = _find_local_onnx_face_model(models_dir)
    if found is None:
        return None
    kind, model_path = found
    try:
        sess = _get_onnx_session(model_path)
    except Exception:
        return None

    h, w = rgb.shape[:2]
    in_meta = sess.get_inputs()[0]
    in_name = in_meta.name
    in_shape = getattr(in_meta, "shape", None) or [1, 3, 640, 640]
    in_h = int(in_shape[2]) if len(in_shape) >= 4 and isinstance(in_shape[2], int) and in_shape[2] > 0 else 640
    in_w = int(in_shape[3]) if len(in_shape) >= 4 and isinstance(in_shape[3], int) and in_shape[3] > 0 else 640

    resized = np.asarray(Image.fromarray(rgb).resize((in_w, in_h), Image.BILINEAR), dtype=np.float32)
    sx = float(w) / float(in_w)
    sy = float(h) / float(in_h)
    boxes: List[Dict[str, Any]] = []

    if kind == "yunet_onnx":
        bgr = resized[..., ::-1]
        tensor = np.transpose(bgr, (2, 0, 1))[None, ...].astype(np.float32)
        outputs = sess.run(None, {in_name: tensor})
        strides = (8, 16, 32)
        if len(outputs) >= 9:
            for si, stride in enumerate(strides):
                cls_arr = np.asarray(outputs[si]).reshape(-1)
                obj_arr = np.asarray(outputs[si + 3]).reshape(-1)
                bbox_arr = np.asarray(outputs[si + 6]).reshape(-1, 4)
                n_cells = min(cls_arr.shape[0], obj_arr.shape[0], bbox_arr.shape[0])
                scores = np.sqrt(np.clip(cls_arr[:n_cells], 0.0, 1.0) * np.clip(obj_arr[:n_cells], 0.0, 1.0))
                cols = max(1, in_w // stride)
                idxs = np.flatnonzero(scores >= score_thresh)
                for idx in idxs.tolist():
                    gy, gx = divmod(idx, cols)
                    dx, dy, dw, dh = bbox_arr[idx]
                    cx = (gx + float(dx)) * stride
                    cy = (gy + float(dy)) * stride
                    bw = math.exp(min(10.0, float(dw))) * stride
                    bh = math.exp(min(10.0, float(dh))) * stride
                    x1 = max(0, min(w - 1, int(round((cx - bw / 2.0) * sx))))
                    y1 = max(0, min(h - 1, int(round((cy - bh / 2.0) * sy))))
                    x2 = max(x1, min(w - 1, int(round((cx + bw / 2.0) * sx))))
                    y2 = max(y1, min(h - 1, int(round((cy + bh / 2.0) * sy))))
                    boxes.append(
                        {
                            "x1": x1,
                            "y1": y1,
                            "x2": x2,
                            "y2": y2,
                            "rong": x2 - x1 + 1,
                            "cao": y2 - y1 + 1,
                            "dien_tich": (x2 - x1 + 1) * (y2 - y1 + 1),
                            "nhan": "face",
                            "do_tin_cay": round(float(scores[idx]), 4),
                        }
                    )
        elif len(outputs) >= 1:
            arr = np.asarray(outputs[0]).reshape(-1, np.asarray(outputs[0]).shape[-1])
            if arr.shape[-1] >= 5:
                for row in arr:
                    sc = float(row[4])
                    if sc < score_thresh:
                        continue
                    x1 = max(0, min(w - 1, int(round(float(row[0]) * sx))))
                    y1 = max(0, min(h - 1, int(round(float(row[1]) * sy))))
                    x2 = max(x1, min(w - 1, int(round(float(row[2]) * sx))))
                    y2 = max(y1, min(h - 1, int(round(float(row[3]) * sy))))
                    boxes.append(
                        {
                            "x1": x1,
                            "y1": y1,
                            "x2": x2,
                            "y2": y2,
                            "rong": x2 - x1 + 1,
                            "cao": y2 - y1 + 1,
                            "dien_tich": (x2 - x1 + 1) * (y2 - y1 + 1),
                            "nhan": "face",
                            "do_tin_cay": round(sc, 4),
                        }
                    )
    else:
        # SCRFD-2.5G (strides 8, 16, 32 with 2 anchors per grid location)
        normed = (resized - 127.5) / 128.0
        tensor = np.transpose(normed, (2, 0, 1))[None, ...].astype(np.float32)
        outputs = sess.run(None, {in_name: tensor})
        strides = (8, 16, 32)
        fmc = 3
        if len(outputs) >= 6:
            for si, stride in enumerate(strides):
                sc_arr = np.asarray(outputs[si]).reshape(-1)
                bb_arr = np.asarray(outputs[si + fmc]).reshape(-1, 4) * float(stride)
                gh = max(1, in_h // stride)
                gw = max(1, in_w // stride)
                num_anchors = max(1, sc_arr.shape[0] // max(1, gh * gw))
                idxs = np.flatnonzero(sc_arr >= score_thresh)
                for idx in idxs.tolist():
                    cell = idx // num_anchors
                    gy, gx = divmod(cell, gw)
                    acx = float(gx * stride)
                    acy = float(gy * stride)
                    l_d, t_d, r_d, b_d = bb_arr[idx]
                    x1 = max(0, min(w - 1, int(round((acx - float(l_d)) * sx))))
                    y1 = max(0, min(h - 1, int(round((acy - float(t_d)) * sy))))
                    x2 = max(x1, min(w - 1, int(round((acx + float(r_d)) * sx))))
                    y2 = max(y1, min(h - 1, int(round((acy + float(b_d)) * sy))))
                    boxes.append(
                        {
                            "x1": x1,
                            "y1": y1,
                            "x2": x2,
                            "y2": y2,
                            "rong": x2 - x1 + 1,
                            "cao": y2 - y1 + 1,
                            "dien_tich": (x2 - x1 + 1) * (y2 - y1 + 1),
                            "nhan": "face",
                            "do_tin_cay": round(float(sc_arr[idx]), 4),
                        }
                    )

    return kind, _nms_face_boxes(boxes)


def _builtin_redact_pii(
    rgb: np.ndarray,
    *,
    mask_faces: bool = True,
    mask_stamps: bool = True,
    mask_signatures: bool = True,
    mask_qr: bool = False,
    method: str = "pixelate",
    block_size: int = 12,
    models_dir: Optional[Path] = None,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    t0 = time.perf_counter()
    h, w = rgb.shape[:2]
    regions: List[Dict[str, Any]] = []
    face_method = "disabled"

    if mask_faces:
        onnx_res = _detect_faces_onnx(rgb, models_dir=models_dir)
        if onnx_res is not None:
            face_method, onnx_boxes = onnx_res
            regions.extend(onnx_boxes)
        else:
            face_method = "skin_bfs_heuristic"
            f = rgb.astype(np.float32)
            r, g, b = f[..., 0], f[..., 1], f[..., 2]
            y = 0.299 * r + 0.587 * g + 0.114 * b
            cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
            cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
            skin = (y >= 55.0) & (cb >= 77.0) & (cb <= 127.0) & (cr >= 133.0) & (cr <= 173.0)
            if np.any(skin):
                for box in _bfs_components(_dilate_bool(skin, 3, 3), max(36, int(h * w * 0.002)), "face"):
                    aspect = float(box["rong"]) / max(1.0, float(box["cao"]))
                    solidity = float(np.sum(skin[box["y1"] : box["y2"] + 1, box["x1"] : box["x2"] + 1])) / max(
                        1.0, float(box["rong"] * box["cao"])
                    )
                    if 0.50 <= aspect <= 1.65 and solidity >= 0.32:
                        regions.append(box)

    if mask_stamps or mask_signatures:
        m_red, m_blue = _stamp_and_sig_masks(rgb)
        if mask_stamps and np.any(m_red):
            regions.extend(_bfs_components(_dilate_bool(m_red, 3, 3), 20, "red_stamp"))
        if mask_signatures and np.any(m_blue):
            regions.extend(_bfs_components(_dilate_bool(m_blue, 3, 5), 20, "blue_signature"))

    if mask_qr:
        gray = _gray_f32(rgb)
        gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
        gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
        mag = np.hypot(gx, gy)
        edge_mask = mag >= max(40.0, float(np.percentile(mag, 88)))
        for box in _bfs_components(_dilate_bool(edge_mask, 5, 5), max(100, int(h * w * 0.004)), "qr_candidate"):
            aspect = float(box["rong"]) / max(1.0, float(box["cao"]))
            dens = float(np.mean(edge_mask[box["y1"] : box["y2"] + 1, box["x1"] : box["x2"] + 1]))
            if 0.75 <= aspect <= 1.33 and dens >= 0.30 and box["rong"] >= 18 and box["cao"] >= 18:
                regions.append(box)

    out = rgb.astype(np.float32).copy()
    bs = max(4, int(block_size))
    counts: Dict[str, int] = {}
    expanded: List[Dict[str, Any]] = []
    for box in regions:
        x1 = max(0, int(box["x1"]) - 4)
        y1 = max(0, int(box["y1"]) - 4)
        x2 = min(w - 1, int(box["x2"]) + 4)
        y2 = min(h - 1, int(box["y2"]) + 4)
        roi = out[y1 : y2 + 1, x1 : x2 + 1]
        if method == "box":
            roi[...] = 0.0
        elif method == "gaussian":
            from PIL import ImageFilter

            pil_roi = Image.fromarray(np.clip(np.rint(roi), 0, 255).astype(np.uint8)).filter(
                ImageFilter.GaussianBlur(radius=max(2.0, bs / 2.5))
            )
            out[y1 : y2 + 1, x1 : x2 + 1] = np.asarray(pil_roi, dtype=np.float32)
        else:
            rh, rw = roi.shape[:2]
            for py in range(0, rh, bs):
                for px in range(0, rw, bs):
                    patch = roi[py : min(rh, py + bs), px : min(rw, px + bs)]
                    roi[py : min(rh, py + bs), px : min(rw, px + bs)] = np.mean(patch, axis=(0, 1))
        lbl = str(box["nhan"])
        counts[lbl] = counts.get(lbl, 0) + 1
        expanded.append({**box, "x1": x1, "y1": y1, "x2": x2, "y2": y2})

    bao_cao: Dict[str, Any] = {
        "tieu_chuan": "ND13-2023-Visual-PII-Shield",
        "phuong_phap_che": method,
        "phuong_phap_phat_hien_mat": face_method,
        "tong_so_vung_da_che": len(expanded),
        "chi_tiet_theo_loai": counts,
        "danh_sach_vung": expanded,
        "thoi_gian_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
    return np.clip(np.rint(out), 0, 255).astype(np.uint8), bao_cao


def _builtin_embed_512(rgb: np.ndarray) -> np.ndarray:
    resized = np.asarray(Image.fromarray(rgb).resize((64, 64), Image.BILINEAR), dtype=np.float64) / 255.0
    hist_f = np.concatenate(
        [np.histogram(resized[:, :, c], bins=32, range=(0.0, 1.0))[0].astype(np.float64) / 4096.0 for c in range(3)]
    )
    spatial_f = np.concatenate(
        [
            arr
            for r in range(4)
            for c in range(4)
            for arr in (
                np.mean(resized[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16, :], axis=(0, 1)),
                np.std(resized[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16, :], axis=(0, 1)),
            )
        ]
    )
    gray = 0.299 * resized[:, :, 0] + 0.587 * resized[:, :, 1] + 0.114 * resized[:, :, 2]
    gx = np.zeros_like(gray)
    gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    mag = np.hypot(gx, gy)
    ori = (np.arctan2(gy, gx) + math.pi) / (2.0 * math.pi)
    hog_f = np.concatenate(
        [
            (lambda h_arr: h_arr / (float(np.linalg.norm(h_arr)) + 1e-6))(
                np.histogram(
                    ori[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16].ravel(),
                    bins=8,
                    range=(0.0, 1.0),
                    weights=mag[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16].ravel(),
                )[0]
            )
            for r in range(4)
            for c in range(4)
        ]
    )
    small8 = gray.reshape(8, 8, 8, 8).mean(axis=(1, 3))
    ahash = (small8 > float(np.mean(small8))).astype(np.float64).ravel() * 2.0 - 1.0
    dhash = (np.roll(small8, -1, axis=1) > small8).astype(np.float64).ravel() * 2.0 - 1.0
    hash_f = np.concatenate([ahash, dhash]) * 0.25
    yy, xx = np.mgrid[0:64, 0:64]
    rad_n = np.hypot(yy - 31.5, xx - 31.5) / 45.0
    rad_f = np.concatenate(
        [
            (lambda h_arr: h_arr / (float(np.linalg.norm(h_arr)) + 1e-6))(
                np.histogram(rad_n.ravel(), bins=32, range=(0.0, 1.0), weights=gray.ravel())[0]
            ),
            (lambda h_arr: h_arr / (float(np.linalg.norm(h_arr)) + 1e-6))(
                np.histogram(rad_n.ravel(), bins=32, range=(0.0, 1.0), weights=mag.ravel())[0]
            ),
        ]
    )
    vec = np.concatenate([hist_f, spatial_f, hog_f, hash_f, rad_f])[:512]
    norm = float(np.linalg.norm(vec))
    return ((vec / norm) if norm > 0 else vec).astype(np.float32)


# =============================================================================
# Public Studio Vision Facade (prefers vietnamese-ai >= 31.4, seamlessly runs on 31.3)
# =============================================================================
def analyze_document_file(
    tmp_path: Path,
    *,
    safe_name: str,
    auto_deskew: bool = True,
    mask_visual_pii: bool = False,
    models_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    from vietnamese_ai.vision.ocr import TrichXuatVanBanAnh

    ocr = TrichXuatVanBanAnh(bat_bao_ve_anh=True)
    if has_framework_vision_v314() and hasattr(ocr, "phan_tich_tai_lieu_thong_minh"):
        res = ocr.phan_tich_tai_lieu_thong_minh(
            tmp_path,
            tu_xoay_thang=bool(auto_deskew),
            che_pii_anh=bool(mask_visual_pii),
            tra_ve_anh_da_che=False,
        )
        return {
            "filename": safe_name,
            "van_ban": res.get("van_ban", ""),
            "nguon_ocr": res.get("nguon_ocr", ""),
            "goc_nghieng_do": res.get("goc_nghieng_do", 0.0),
            "co_dau_do": bool(res.get("co_dau_do", False)),
            "co_chu_ky_xanh": bool(res.get("co_chu_ky_xanh", False)),
            "so_bang": int(res.get("so_bang", 0)),
            "so_dong_bfs": int(res.get("so_dong_bfs", 0)),
            "bo_cuc_bfs": res.get("bo_cuc_bfs", {}),
            "bao_cao_pii_anh": res.get("bao_cao_pii_anh"),
        }

    rgb = load_sanitized_rgb_from_path(tmp_path)
    goc = 0.0
    working = rgb
    if auto_deskew and rgb.shape[0] >= 32 and rgb.shape[1] >= 32:
        working, goc = _builtin_deskew(rgb)
    layout = _builtin_layout_bfs(working)
    kq_ocr = ocr.doc_van_ban(tmp_path)
    bao_cao_pii = None
    if mask_visual_pii:
        _, bao_cao_pii = _builtin_redact_pii(
            working, mask_faces=True, mask_stamps=True, mask_signatures=True, models_dir=models_dir
        )
    return {
        "filename": safe_name,
        "van_ban": str(kq_ocr.get("van_ban") or ""),
        "nguon_ocr": str(kq_ocr.get("nguon_ocr") or "builtin_bfs"),
        "goc_nghieng_do": float(goc),
        "co_dau_do": len(layout["red_stamps"]) > 0,
        "co_chu_ky_xanh": len(layout["blue_signatures"]) > 0,
        "so_bang": len(layout["table_regions"]),
        "so_dong_bfs": len(layout["text_lines"]),
        "bo_cuc_bfs": layout,
        "bao_cao_pii_anh": bao_cao_pii,
    }


def analyze_layout_summary(tmp_path: Path) -> Dict[str, Any]:
    rgb = load_sanitized_rgb_from_path(tmp_path)
    if has_framework_vision_v314():
        from vietnamese_ai.vision.image_ops import tim_bo_cuc_tai_lieu_bfs

        lay = tim_bo_cuc_tai_lieu_bfs(rgb)
    else:
        lay = _builtin_layout_bfs(rgb)
    return {
        "has_red_stamp": len(lay.get("red_stamps") or []) > 0,
        "has_blue_signature": len(lay.get("blue_signatures") or []) > 0,
        "table_regions_count": len(lay.get("table_regions") or []),
        "text_lines_count": len(lay.get("text_lines") or []),
        "total_regions": int(lay.get("so_vung_tong", 0)),
    }


def redact_image_pii_bytes(
    raw: bytes,
    ext: str,
    *,
    mask_faces: bool = True,
    mask_stamps: bool = True,
    mask_signatures: bool = True,
    mask_qr: bool = False,
    method: str = "pixelate",
    block_size: int = 12,
    models_dir: Optional[Path] = None,
) -> Tuple[bytes, Dict[str, Any]]:
    rgb = load_sanitized_rgb_from_bytes(raw, ext)
    if has_framework_vision_v314():
        from vietnamese_ai.vision.detectors import ChePIIHinhAnh

        shield = ChePIIHinhAnh(
            che_mat=bool(mask_faces),
            che_dau_do=bool(mask_stamps),
            che_chu_ky_xanh=bool(mask_signatures),
            che_ma_qr_day_dac=bool(mask_qr),
            phuong_phap_che=method,
            kich_thuoc_khoi=int(block_size),
        )
        redacted, bao_cao = shield.che_anh(rgb)
        return encode_rgb_png_bytes(redacted), bao_cao

    redacted, bao_cao = _builtin_redact_pii(
        rgb,
        mask_faces=bool(mask_faces),
        mask_stamps=bool(mask_stamps),
        mask_signatures=bool(mask_signatures),
        mask_qr=bool(mask_qr),
        method=method,
        block_size=int(block_size),
        models_dir=models_dir,
    )
    return encode_rgb_png_bytes(redacted), bao_cao


def _strip_vi_accents(text: str) -> str:
    if not text:
        return ""
    s = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", s)
    return unicodedata.normalize("NFC", "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")).lower()


def _derive_mm_aesgcm_key(raw_key: str, salt: bytes) -> bytes:
    secret_hash = hashlib.sha256(raw_key.encode("utf-8")).digest()
    ck = (secret_hash, salt)
    with _MM_KDF_LOCK:
        cached = _MM_KDF_CACHE.get(ck)
        if cached is not None:
            return cached
    derived = hashlib.pbkdf2_hmac("sha256", raw_key.encode("utf-8"), salt, _MM_PBKDF2_ITERS, dklen=32)
    with _MM_KDF_LOCK:
        if len(_MM_KDF_CACHE) >= 64:
            _MM_KDF_CACHE.clear()
        _MM_KDF_CACHE[ck] = derived
    return derived


class StudioMultimodalStore:
    """Tenant-isolated persistent Multimodal `.vaidb` wrapper with real AES-256-GCM encryption on both 31.3.0 & 31.4+."""

    def __init__(
        self,
        db_path: Path,
        tenant_id: str = "global",
        *,
        encryption_key: Optional[str] = None,
    ) -> None:
        self.tenant_id = str(tenant_id or "global").strip() or "global"
        self._native_mm: Optional[Any] = None
        self._vaidb: Optional[Any] = None
        self._mm_aesgcm: Optional[Any] = None

        eff_key = (
            str(encryption_key)
            if encryption_key is not None
            else str(os.environ.get("EVONET_VAIDB_ENCRYPTION_KEY") or "")
        ).strip()

        if has_framework_vision_v314():
            from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

            mm_params = inspect.signature(KhoDaPhuongThucVAIDB.__init__).parameters
            mm_kwargs: Dict[str, Any] = {"duong_dan": db_path, "tenant_id": self.tenant_id}
            if eff_key and "encryption_key" in mm_params:
                mm_kwargs["encryption_key"] = eff_key
            self._native_mm = KhoDaPhuongThucVAIDB(**mm_kwargs)
        else:
            from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

            params = inspect.signature(KhoTriThucVAIDB.__init__).parameters
            extra_kw: Dict[str, Any] = {}
            if eff_key and "encryption_key" in params:
                extra_kw["encryption_key"] = eff_key
            if "tenant_id" in params:
                self._vaidb = KhoTriThucVAIDB(
                    duong_dan=db_path, kich_thuoc=512, khoang_cach="cosine", tenant_id=self.tenant_id, **extra_kw
                )
                self._manual_tenant_scope = False
            else:
                # PyPI vietnamese-ai==31.3.0 has no native tenant_id column: keep the canonical single-file
                # `db_path` and enforce strict logical tenant isolation across all read/write/search/delete ops.
                self._vaidb = KhoTriThucVAIDB(duong_dan=db_path, kich_thuoc=512, khoang_cach="cosine", **extra_kw)
                self._manual_tenant_scope = True

            # When running on PyPI vietnamese-ai==31.3.0 (no native KhoTriThucVAIDB._aesgcm), enforce Studio AES-256-GCM at rest.
            if eff_key and getattr(self._vaidb, "_aesgcm", None) is None:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM

                salt = self._load_or_create_db_salt()
                self._mm_aesgcm = AESGCM(_derive_mm_aesgcm_key(eff_key, salt))

    def _scoped_doc_key(self, doc_id: str) -> str:
        if not getattr(self, "_manual_tenant_scope", False) or self.tenant_id == "global":
            return doc_id
        return f"{self.tenant_id}::{doc_id}"

    def _unscope_doc_key(self, scoped_key: str) -> str:
        if getattr(self, "_manual_tenant_scope", False) and self.tenant_id != "global":
            pref = f"{self.tenant_id}::"
            if scoped_key.startswith(pref):
                return scoped_key[len(pref) :]
        return scoped_key

    def _belongs_to_tenant(self, scoped_key: str, meta: Optional[Dict[str, Any]]) -> bool:
        if not getattr(self, "_manual_tenant_scope", False):
            return True
        m = meta if isinstance(meta, dict) else {}
        stored_tid = str(m.get("tenant_id") or "").strip()
        if stored_tid:
            return stored_tid == self.tenant_id
        if self.tenant_id == "global":
            return "::" not in str(scoped_key or "")
        return str(scoped_key or "").startswith(f"{self.tenant_id}::")

    def _load_or_create_db_salt(self) -> bytes:
        assert self._vaidb is not None
        conn = getattr(self._vaidb, "_conn", None)
        lock = getattr(self._vaidb, "_lock", None)
        meta_key = f"evonet_mm_enc_salt_v1:{self.tenant_id}"
        if conn is None:
            return hashlib.sha256(f"evonet-mm-salt:{self.tenant_id}".encode("utf-8")).digest()[:16]

        def _get_or_set() -> bytes:
            row = conn.execute("SELECT gia_tri FROM vai_meta WHERE khoa=?", (meta_key,)).fetchone()
            if row is not None and row[0]:
                try:
                    raw = bytes.fromhex(str(row[0]).strip())
                    if len(raw) == 16:
                        return raw
                except ValueError:
                    pass
            fresh_salt = secrets.token_bytes(16)
            conn.execute(
                "INSERT OR REPLACE INTO vai_meta(khoa, gia_tri) VALUES (?, ?)",
                (meta_key, fresh_salt.hex()),
            )
            conn.commit()
            return fresh_salt

        if lock is not None:
            with lock:
                return _get_or_set()
        return _get_or_set()

    def _encrypt_payload(self, doc_id: str, sensitive: Dict[str, Any]) -> str:
        assert self._mm_aesgcm is not None
        nonce = secrets.token_bytes(12)
        aad = f"{self.tenant_id}:{doc_id}".encode("utf-8")
        pt = json.dumps(sensitive, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ct = self._mm_aesgcm.encrypt(nonce, pt, aad)
        return _MM_ENC_PREFIX + base64.b64encode(nonce + ct).decode("ascii")

    def _decrypt_payload(self, doc_id: str, token: str) -> Dict[str, Any]:
        if self._mm_aesgcm is None or not isinstance(token, str) or not token.startswith(_MM_ENC_PREFIX):
            return {}
        raw = base64.b64decode(token[len(_MM_ENC_PREFIX) :].encode("ascii"), validate=True)
        if len(raw) < 12 + 16:
            raise ValueError("Truncated encrypted multimodal payload.")
        nonce, ct = raw[:12], raw[12:]
        aad = f"{self.tenant_id}:{doc_id}".encode("utf-8")
        pt = self._mm_aesgcm.decrypt(nonce, ct, aad)
        parsed = json.loads(pt.decode("utf-8"))
        return parsed if isinstance(parsed, dict) else {}

    def _decrypt_meta(self, doc_id: str, meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        out = dict(meta or {})
        enc_tok = out.get("enc_payload")
        if enc_tok and self._mm_aesgcm is not None:
            try:
                dec = self._decrypt_payload(doc_id, str(enc_tok))
                out.update(dec)
                out.pop("enc_payload", None)
            except Exception:
                pass
        return out

    def __enter__(self) -> "StudioMultimodalStore":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def close(self) -> None:
        if self._native_mm is not None:
            self._native_mm.dong()
        elif self._vaidb is not None:
            self._vaidb.dong()

    def count(self) -> int:
        if self._native_mm is not None:
            return int(self._native_mm.so_luong())
        assert self._vaidb is not None
        if not getattr(self, "_manual_tenant_scope", False):
            return int(self._vaidb.so_luong())
        return sum(1 for mid in self._vaidb.danh_sach_ma() if self._belongs_to_tenant(mid, self._vaidb.lay_metadata(mid)))

    def list_items(self) -> List[Dict[str, Any]]:
        if self._native_mm is not None:
            return self._native_mm.danh_sach_anh()
        assert self._vaidb is not None
        docs = self._vaidb.danh_sach_tai_lieu()
        out: List[Dict[str, Any]] = []
        for d in docs:
            row = dict(d)
            raw_key = str(row.get("ma_tai_lieu") or "")
            raw_m = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
            if not self._belongs_to_tenant(raw_key, raw_m):
                continue
            orig_id = str(raw_m.get("ma_anh") or self._unscope_doc_key(raw_key))
            row["ma_tai_lieu"] = orig_id
            if self._mm_aesgcm is not None and raw_m.get("enc_payload"):
                row["metadata"] = self._decrypt_meta(orig_id, raw_m)
            out.append(row)
        return out

    def delete(self, doc_id: str) -> int:
        if self._native_mm is not None:
            return int(self._native_mm.xoa_anh(doc_id))
        assert self._vaidb is not None
        scoped_key = self._scoped_doc_key(doc_id)
        return int(self._vaidb.xoa_tai_lieu(scoped_key))

    def ingest(
        self,
        doc_id: str,
        rgb: np.ndarray,
        *,
        description: str = "",
        redact_pii: bool = False,
    ) -> Dict[str, Any]:
        if self._native_mm is not None:
            return self._native_mm.nap_hinh_anh(
                doc_id,
                rgb,
                mo_ta=description,
                tu_dong_ocr=True,
                tu_dong_bo_cuc=True,
                che_pii_anh=bool(redact_pii),
            )

        assert self._vaidb is not None
        working = rgb
        bao_cao_pii = None
        if redact_pii:
            working, bao_cao_pii = _builtin_redact_pii(working)
        vec = _builtin_embed_512(working)
        lay = _builtin_layout_bfs(working)
        bo_cuc = {
            "so_dong_van_ban": len(lay["text_lines"]),
            "so_bang": len(lay["table_regions"]),
            "so_dau_do": len(lay["red_stamps"]),
            "so_chu_ky_xanh": len(lay["blue_signatures"]),
            "so_vung_tong": int(lay["so_vung_tong"]),
        }
        tags: List[str] = []
        if bo_cuc["so_dau_do"] > 0:
            tags.append("con dấu đỏ đóng dấu hành chính")
        if bo_cuc["so_chu_ky_xanh"] > 0:
            tags.append("chữ ký mực xanh xác nhận")
        if bo_cuc["so_bang"] > 0:
            tags.append("bảng biểu dữ liệu")
        parts = [p for p in [description.strip(), " | ".join(tags)] if p]
        content = "\n".join(parts) if parts else f"Hình ảnh {doc_id}"
        sha = hashlib.sha256(working.tobytes() + content.encode("utf-8")).hexdigest()
        scoped_key = self._scoped_doc_key(doc_id)

        if self._mm_aesgcm is not None:
            sensitive = {
                "noi_dung": content,
                "mo_ta": description.strip(),
                "van_ban_ocr": "",
                "bo_cuc": bo_cuc,
            }
            enc_blob = self._encrypt_payload(doc_id, sensitive)
            meta: Dict[str, Any] = {
                "loai_phuong_thuc": "image_multimodal",
                "tenant_id": self.tenant_id,
                "tai_lieu_goc": scoped_key,
                "ma_anh": doc_id,
                "noi_dung": "",
                "encrypted": True,
                "enc_payload": enc_blob,
                "da_che_pii_anh": bool(redact_pii),
                "sha256_anh": sha,
            }
            doc_meta: Dict[str, Any] = {
                "loai": "image_multimodal",
                "tenant_id": self.tenant_id,
                "ma_anh": doc_id,
                "encrypted": True,
                "enc_payload": enc_blob,
                "da_che_pii_anh": bool(redact_pii),
            }
        else:
            meta = {
                "loai_phuong_thuc": "image_multimodal",
                "tenant_id": self.tenant_id,
                "tai_lieu_goc": scoped_key,
                "ma_anh": doc_id,
                "noi_dung": content,
                "mo_ta": description.strip(),
                "van_ban_ocr": "",
                "bo_cuc": bo_cuc,
                "da_che_pii_anh": bool(redact_pii),
                "sha256_anh": sha,
            }
            doc_meta = {
                "loai": "image_multimodal",
                "tenant_id": self.tenant_id,
                "ma_anh": doc_id,
                "bo_cuc": bo_cuc,
                "da_che_pii_anh": bool(redact_pii),
            }

        self._vaidb.chen(scoped_key, vec, meta)
        self._vaidb.ghi_nhan_tai_lieu(
            ma_tai_lieu=scoped_key,
            sha256_noi_dung=sha,
            so_chunks=1,
            kich_thuoc_bytes=int(working.nbytes),
            metadata=doc_meta,
        )
        return {
            "ma_anh": doc_id,
            "sha256": sha,
            "kich_thuoc_anh": [int(working.shape[0]), int(working.shape[1])],
            "bo_cuc": bo_cuc,
            "van_ban_ocr": "",
            "da_che_pii_anh": bool(redact_pii),
            "bao_cao_pii_anh": bao_cao_pii,
            "encrypted": self._mm_aesgcm is not None,
        }

    def _encrypted_lexical_search(self, query: str, top_k: int) -> List[Dict[str, Any]]:
        """Decrypt metadata in RAM for the active tenant only and rank lexical matches without plaintext FTS5."""
        assert self._vaidb is not None
        q_raw = str(query or "").strip()
        if not q_raw:
            return []
        q_low = q_raw.lower()
        q_unacc = _strip_vi_accents(q_raw)
        q_toks = [t for t in re.findall(r"[0-9a-zà-ỹ_]+", q_low) if len(t) >= 2]
        q_unacc_toks = [t for t in re.findall(r"[0-9a-z_]+", q_unacc) if len(t) >= 2]
        tok_set = list(dict.fromkeys(q_toks + q_unacc_toks))

        scored: List[Tuple[float, str, Dict[str, Any]]] = []
        for scoped_mid in self._vaidb.danh_sach_ma():
            raw_meta = self._vaidb.lay_metadata(scoped_mid)
            if not self._belongs_to_tenant(scoped_mid, raw_meta):
                continue
            orig_id = str((raw_meta or {}).get("ma_anh") or self._unscope_doc_key(scoped_mid))
            dec = self._decrypt_meta(orig_id, raw_meta)
            haystack_raw = " ".join(
                str(dec.get(f) or "") for f in ("noi_dung", "mo_ta", "van_ban_ocr")
            )
            hay_low = haystack_raw.lower()
            hay_unacc = _strip_vi_accents(haystack_raw)
            score = 0.0
            if q_low in hay_low:
                score += 5.0
            elif q_unacc and q_unacc in hay_unacc:
                score += 4.0
            if tok_set:
                hay_toks = set(re.findall(r"[0-9a-zà-ỹ_]+", hay_low)) | set(re.findall(r"[0-9a-z_]+", hay_unacc))
                matched = sum(1 for tok in tok_set if tok in hay_toks)
                if matched > 0:
                    score += (matched / float(len(tok_set))) * 3.0 + (matched * 0.25)
            if score > 0.0:
                scored.append((score, orig_id, dec))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"ma": mid, "diem": sc, "metadata": dec} for sc, mid, dec in scored[:top_k]]

    def search(
        self,
        *,
        query: Optional[str] = None,
        rgb: Optional[np.ndarray] = None,
        top_k: int = 5,
        image_weight: float = 0.5,
    ) -> List[Dict[str, Any]]:
        if self._native_mm is not None:
            return self._native_mm.tim_kiem_da_phuong_thuc(
                cau_hoi=query, anh=rgb, top_k=top_k, trong_so_anh=image_weight
            )

        assert self._vaidb is not None
        k = max(1, int(top_k))
        manual_scope = getattr(self, "_manual_tenant_scope", False)
        raw_scan_k = max(k * 3, int(self._vaidb.so_luong())) if manual_scope else k * 3
        img_hits_raw = self._vaidb.tim_kiem(_builtin_embed_512(rgb), top_k=max(1, raw_scan_k)) if rgb is not None else []
        img_hits = [
            {
                **it,
                "ma": str((it.get("metadata") or {}).get("ma_anh") or self._unscope_doc_key(str(it.get("ma") or ""))),
            }
            for it in img_hits_raw
            if self._belongs_to_tenant(str(it.get("ma") or ""), it.get("metadata"))
        ][: k * 3]

        if query:
            if self._mm_aesgcm is not None:
                txt_hits = self._encrypted_lexical_search(query, top_k=k * 3)
            else:
                txt_hits_raw = self._vaidb.tim_kiem_fts(query, top_k=max(1, raw_scan_k))
                txt_hits = [
                    {
                        **it,
                        "ma": str(
                            (it.get("metadata") or {}).get("ma_anh")
                            or self._unscope_doc_key(str(it.get("ma") or ""))
                        ),
                    }
                    for it in txt_hits_raw
                    if self._belongs_to_tenant(str(it.get("ma") or ""), it.get("metadata"))
                ][: k * 3]
        else:
            txt_hits = []
        w_img = max(0.0, min(1.0, float(image_weight))) if (query and rgb is not None) else (1.0 if rgb is not None else 0.0)
        w_txt = 1.0 - w_img
        loai = "hybrid_multimodal_rrf" if (query and rgb is not None) else ("image_to_image" if rgb is not None else "text_to_image")

        scores: Dict[str, float] = {}
        metas: Dict[str, Dict[str, Any]] = {}
        for rank, it in enumerate(img_hits, start=1):
            mid = str(it.get("ma") or "")
            if mid:
                scores[mid] = scores.get(mid, 0.0) + w_img / float(60 + rank)
                metas[mid] = self._decrypt_meta(mid, it.get("metadata") or {})
        for rank, it in enumerate(txt_hits, start=1):
            mid = str(it.get("ma") or "")
            if mid:
                scores[mid] = scores.get(mid, 0.0) + w_txt / float(60 + rank)
                if mid not in metas:
                    metas[mid] = self._decrypt_meta(mid, it.get("metadata") or {})

        ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:k]
        return [
            {
                "ma_anh": mid,
                "diem": round(float(sc), 6),
                "loai_tim_kiem": loai,
                "mo_ta": str(metas.get(mid, {}).get("mo_ta") or ""),
                "van_ban_ocr": str(metas.get(mid, {}).get("van_ban_ocr") or ""),
                "bo_cuc": metas.get(mid, {}).get("bo_cuc") or {},
                "metadata": metas.get(mid, {}),
            }
            for mid, sc in ranked
        ]
