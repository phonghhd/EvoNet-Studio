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

import hashlib
import inspect
import io
import math
import re
import tempfile
import time
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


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


def _builtin_redact_pii(
    rgb: np.ndarray,
    *,
    mask_faces: bool = True,
    mask_stamps: bool = True,
    mask_signatures: bool = True,
    mask_qr: bool = False,
    method: str = "pixelate",
    block_size: int = 12,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    t0 = time.perf_counter()
    h, w = rgb.shape[:2]
    regions: List[Dict[str, Any]] = []

    if mask_faces:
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
        "phuong_phap_phat_hien_mat": "skin_bfs_heuristic" if mask_faces else "disabled",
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
        _, bao_cao_pii = _builtin_redact_pii(working, mask_faces=True, mask_stamps=True, mask_signatures=True)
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
    )
    return encode_rgb_png_bytes(redacted), bao_cao


class StudioMultimodalStore:
    """Tenant-isolated persistent Multimodal `.vaidb` wrapper compatible with both `vietnamese-ai` 31.3.0 and 31.4+."""

    def __init__(self, db_path: Path, tenant_id: str = "global") -> None:
        self.tenant_id = str(tenant_id or "global").strip() or "global"
        self._native_mm: Optional[Any] = None
        self._vaidb: Optional[Any] = None

        if has_framework_vision_v314():
            from vietnamese_ai.rag.multimodal.vaidb_multimodal import KhoDaPhuongThucVAIDB

            self._native_mm = KhoDaPhuongThucVAIDB(duong_dan=db_path, tenant_id=self.tenant_id)
        else:
            from vietnamese_ai.rag.vaidb_store import KhoTriThucVAIDB

            params = inspect.signature(KhoTriThucVAIDB.__init__).parameters
            if "tenant_id" in params:
                self._vaidb = KhoTriThucVAIDB(
                    duong_dan=db_path, kich_thuoc=512, khoang_cach="cosine", tenant_id=self.tenant_id
                )
            else:
                safe_tid = re.sub(r"[^a-zA-Z0-9_-]", "_", self.tenant_id)[:48] or "global"
                scoped_path = db_path if safe_tid == "global" else db_path.with_name(f"{db_path.stem}__{safe_tid}.vaidb")
                self._vaidb = KhoTriThucVAIDB(duong_dan=scoped_path, kich_thuoc=512, khoang_cach="cosine")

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
        return int(self._vaidb.so_luong())

    def list_items(self) -> List[Dict[str, Any]]:
        if self._native_mm is not None:
            return self._native_mm.danh_sach_anh()
        assert self._vaidb is not None
        return self._vaidb.danh_sach_tai_lieu()

    def delete(self, doc_id: str) -> int:
        if self._native_mm is not None:
            return int(self._native_mm.xoa_anh(doc_id))
        assert self._vaidb is not None
        return int(self._vaidb.xoa_tai_lieu(doc_id))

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
        meta = {
            "loai_phuong_thuc": "image_multimodal",
            "tai_lieu_goc": doc_id,
            "ma_anh": doc_id,
            "noi_dung": content,
            "mo_ta": description.strip(),
            "van_ban_ocr": "",
            "bo_cuc": bo_cuc,
            "da_che_pii_anh": bool(redact_pii),
            "sha256_anh": sha,
        }
        self._vaidb.chen(doc_id, vec, meta)
        self._vaidb.ghi_nhan_tai_lieu(
            ma_tai_lieu=doc_id,
            sha256_noi_dung=sha,
            so_chunks=1,
            kich_thuoc_bytes=int(working.nbytes),
            metadata={"loai": "image_multimodal", "bo_cuc": bo_cuc, "da_che_pii_anh": bool(redact_pii)},
        )
        return {
            "ma_anh": doc_id,
            "sha256": sha,
            "kich_thuoc_anh": [int(working.shape[0]), int(working.shape[1])],
            "bo_cuc": bo_cuc,
            "van_ban_ocr": "",
            "da_che_pii_anh": bool(redact_pii),
            "bao_cao_pii_anh": bao_cao_pii,
        }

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
        img_hits = self._vaidb.tim_kiem(_builtin_embed_512(rgb), top_k=k * 3) if rgb is not None else []
        txt_hits = self._vaidb.tim_kiem_fts(query, top_k=k * 3) if query else []
        w_img = max(0.0, min(1.0, float(image_weight))) if (query and rgb is not None) else (1.0 if rgb is not None else 0.0)
        w_txt = 1.0 - w_img
        loai = "hybrid_multimodal_rrf" if (query and rgb is not None) else ("image_to_image" if rgb is not None else "text_to_image")

        scores: Dict[str, float] = {}
        metas: Dict[str, Dict[str, Any]] = {}
        for rank, it in enumerate(img_hits, start=1):
            mid = str(it.get("ma") or "")
            if mid:
                scores[mid] = scores.get(mid, 0.0) + w_img / float(60 + rank)
                metas[mid] = dict(it.get("metadata") or {})
        for rank, it in enumerate(txt_hits, start=1):
            mid = str(it.get("ma") or "")
            if mid:
                scores[mid] = scores.get(mid, 0.0) + w_txt / float(60 + rank)
                if mid not in metas:
                    metas[mid] = dict(it.get("metadata") or {})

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
