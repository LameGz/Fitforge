"""Image preprocessing, lightweight background cutout, and Lab-space dominant color extraction.

Combines design patterns from:
- tandpfun/wardrobe (centered transparent PNG framing + content-hash deduplication)
- docs/03-architecture-and-schemas.md (masked CIELAB color extraction avoiding white-garment bugs)
"""

from __future__ import annotations

import colorsys
import hashlib
import io
import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps


def _rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert uint8 RGB array (..., 3) to approximate CIELAB (D65)."""
    arr = rgb.astype(np.float32) / 255.0
    mask = arr > 0.04045
    lin = np.where(mask, np.power((arr + 0.055) / 1.055, 2.4), arr / 12.92)

    x = (lin[..., 0] * 0.4124564 + lin[..., 1] * 0.3575761 + lin[..., 2] * 0.1804375) / 0.95047
    y = (lin[..., 0] * 0.2126729 + lin[..., 1] * 0.7151522 + lin[..., 2] * 0.0721750) / 1.00000
    z = (lin[..., 0] * 0.0193339 + lin[..., 1] * 0.1191920 + lin[..., 2] * 0.9503041) / 1.08883

    eps = 0.008856
    kappa = 903.3
    fx = np.where(x > eps, np.cbrt(np.maximum(x, 1e-8)), (kappa * x + 16.0) / 116.0)
    fy = np.where(y > eps, np.cbrt(np.maximum(y, 1e-8)), (kappa * y + 16.0) / 116.0)
    fz = np.where(z > eps, np.cbrt(np.maximum(z, 1e-8)), (kappa * z + 16.0) / 116.0)

    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    r = max(0, min(255, int(rgb[0])))
    g = max(0, min(255, int(rgb[1])))
    b = max(0, min(255, int(rgb[2])))
    return f"#{r:02x}{g:02x}{b:02x}"


def classify_color_zh(rgb: tuple[int, int, int], lab: tuple[float, float, float]) -> dict[str, Any]:
    """Classify a color into Chinese fashion color name + lightness/saturation tiers."""
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    h, s, _v = colorsys.rgb_to_hsv(r, g, b)
    hue_deg = h * 360.0
    L, a_val, b_val = lab
    chroma = math.hypot(a_val, b_val)

    # Lightness tier (aligned with Yibao明度阶梯)
    if L >= 72:
        lightness_tier = "high"
    elif L >= 38:
        lightness_tier = "mid"
    else:
        lightness_tier = "low"

    # Neutral / saturation tier (aligned with高饱和 vs 低饱和浅彩规则)
    if chroma < 10.5 or s < 0.11:
        saturation_tier = "neutral"
        is_neutral = True
        if L < 22:
            name = "黑色"
        elif L < 42:
            name = "炭灰"
        elif L < 68:
            name = "中灰"
        elif L < 86:
            name = "浅灰" if b_val < 3 else "米白"
        else:
            name = "纯白" if b_val < 3 else "奶白"
    else:
        is_neutral = False
        saturation_tier = "high" if (chroma >= 36 and s >= 0.42) else "low"
        # Earth tones / browns / khakis / beiges are treated as warm neutrals in styling
        if 15 <= hue_deg <= 52:
            if L < 35:
                name = "深咖"
                is_neutral = True
            elif L < 56:
                name = "深棕" if s > 0.35 else "咖棕"
                is_neutral = True
            elif L < 74:
                name = "焦糖棕" if s > 0.45 else "卡其驼"
                is_neutral = True
            else:
                name = "燕麦米" if s < 0.28 else "杏色"
                is_neutral = True
        elif hue_deg < 15 or hue_deg >= 340:
            if L < 36:
                name = "酒红"
            elif s < 0.35:
                name = "豆沙粉" if L > 60 else "砖红"
            else:
                name = "正红" if L < 68 else "珊瑚红"
        elif 52 < hue_deg <= 75:
            name = "姜黄" if L < 68 else "奶油黄"
        elif 75 < hue_deg <= 165:
            if L < 38:
                name = "军绿" if s < 0.42 else "墨绿"
            elif s < 0.32:
                name = "灰绿"
            else:
                name = "牛油果绿" if hue_deg < 115 else "翠绿"
        elif 165 < hue_deg <= 255:
            if L < 32:
                name = "藏青"
                is_neutral = True
            elif s < 0.32 and L >= 62:
                name = "雾霾蓝"
            elif hue_deg <= 225:
                name = "牛仔蓝" if L < 62 else "浅天蓝"
            else:
                name = "宝蓝" if s > 0.5 else "靛蓝"
        elif 255 < hue_deg <= 305:
            name = "深紫" if L < 42 else ("香芋紫" if L > 65 else "紫色")
        else:
            name = "玫红" if s > 0.45 else "藕粉"

    return {
        "name": name,
        "lightness_tier": lightness_tier,
        "saturation_tier": saturation_tier,
        "is_neutral": is_neutral,
        "hue_deg": round(hue_deg, 1),
        "chroma": round(chroma, 1),
    }


def _rembg_available() -> bool:
    try:
        import rembg  # noqa: F401
        return True
    except ImportError:
        return False


def has_rembg() -> bool:
    return _rembg_available()


def _border_flood_cutout(img_rgba: Image.Image, tolerance: float = 28.0) -> Image.Image:
    """Fast, zero-dependency background removal for flat-lay/hanger photos via border Lab flood-fill."""
    arr = np.array(img_rgba.convert("RGBA"))
    h, w, _ = arr.shape
    # If image already has meaningful transparency, keep its alpha!
    alpha = arr[..., 3]
    if np.mean(alpha < 16) > 0.08:
        return img_rgba.convert("RGBA")

    rgb = arr[..., :3]
    lab = _rgb_to_lab(rgb)

    # Sample border ring pixels to estimate background color(s)
    border_pts = np.concatenate(
        [
            lab[0, :, :],
            lab[-1, :, :],
            lab[:, 0, :],
            lab[:, -1, :],
        ],
        axis=0,
    )
    bg_med = np.median(border_pts, axis=0)
    # Check if border is reasonably uniform (avoid destroying busy outdoor photos)
    border_spread = float(np.median(np.linalg.norm(border_pts - bg_med, axis=-1)))
    if border_spread > 26.0:
        # Busy background: keep original opaque image rather than mangling garment
        return img_rgba.convert("RGBA")

    dist = np.linalg.norm(lab - bg_med, axis=-1)
    # Pure white / ultra-uniform studio backdrop needs tight tolerance so light-grey/oatmeal clothes stay intact
    if border_spread < 2.5:
        eff_tol = min(tolerance, 10.5)
    elif border_spread < 6.0:
        eff_tol = min(tolerance, 15.0)
    else:
        eff_tol = max(tolerance, border_spread * 1.6 + 8.0)
    bg_candidate = dist < eff_tol

    # BFS flood-fill only from outer edges so interior garment parts matching bg color stay intact!
    visited = np.zeros((h, w), dtype=bool)
    queue: list[tuple[int, int]] = []
    for x in range(w):
        if bg_candidate[0, x]:
            visited[0, x] = True
            queue.append((0, x))
        if bg_candidate[h - 1, x]:
            visited[h - 1, x] = True
            queue.append((h - 1, x))
    for y in range(1, h - 1):
        if bg_candidate[y, 0]:
            visited[y, 0] = True
            queue.append((y, 0))
        if bg_candidate[y, w - 1]:
            visited[y, w - 1] = True
            queue.append((y, w - 1))

    head = 0
    while head < len(queue):
        cy, cx = queue[head]
        head += 1
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_candidate[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))

    fg_ratio = 1.0 - float(np.mean(visited))
    if fg_ratio < 0.05 or fg_ratio > 0.985:
        return img_rgba.convert("RGBA")

    out = arr.copy()
    # Soft feather on immediate boundary pixels
    out[visited, 3] = 0
    return Image.fromarray(out, mode="RGBA")


def frame_transparent_garment(img_rgba: Image.Image, canvas_size: int = 960, occupancy: float = 0.86) -> Image.Image:
    """Trim transparent margins and center the garment cleanly on a square transparent canvas."""
    rgba = img_rgba.convert("RGBA")
    arr = np.array(rgba)
    ys, xs = np.where(arr[..., 3] > 12)
    if len(xs) == 0 or len(ys) == 0:
        return rgba

    trimmed = rgba.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    target = round(canvas_size * occupancy)
    tw, th = trimmed.size
    scale = min(target / max(tw, 1), target / max(th, 1))
    nw = max(1, round(tw * scale))
    nh = max(1, round(th * scale))
    resized = trimmed.resize((nw, nh), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    canvas.paste(resized, ((canvas_size - nw) // 2, (canvas_size - nh) // 2), resized)
    return canvas


def extract_masked_palette(img_rgba: Image.Image, k: int = 3) -> list[dict[str, Any]]:
    """Extract primary/secondary colors from foreground pixels using CIELAB K-Means.

    Preserves white & black garments accurately (unlike color-thief-py).
    """
    small = img_rgba.convert("RGBA")
    small.thumbnail((160, 160), Image.Resampling.LANCZOS)
    arr = np.array(small)
    alpha = arr[..., 3]
    fg_mask = alpha > 140

    # If image wasn't cut out (all opaque), sample center 64% crop to reduce background bias
    if np.mean(fg_mask) > 0.96:
        h, w = fg_mask.shape
        cy0, cy1 = int(h * 0.18), int(h * 0.82)
        cx0, cx1 = int(w * 0.18), int(w * 0.82)
        pixels_rgb = arr[cy0:cy1, cx0:cx1, :3].reshape(-1, 3)
    else:
        pixels_rgb = arr[fg_mask, :3]

    if len(pixels_rgb) < 16:
        pixels_rgb = arr[..., :3].reshape(-1, 3)

    # Deterministic subsample for speed
    if len(pixels_rgb) > 4000:
        step = max(1, len(pixels_rgb) // 4000)
        pixels_rgb = pixels_rgb[::step]

    pixels_lab = _rgb_to_lab(pixels_rgb)
    n = len(pixels_lab)
    k = min(k, max(1, n))

    # Deterministic k-means++ initialization
    centroids = np.empty((k, 3), dtype=np.float32)
    centroids[0] = pixels_lab[n // 2]
    for ci in range(1, k):
        d2 = np.min(np.sum((pixels_lab[:, None, :] - centroids[None, :ci, :]) ** 2, axis=-1), axis=1)
        idx = int(np.argmax(d2))
        centroids[ci] = pixels_lab[idx]

    labels = np.zeros(n, dtype=np.int32)
    for _ in range(12):
        dists = np.sum((pixels_lab[:, None, :] - centroids[None, :, :]) ** 2, axis=-1)
        new_labels = np.argmin(dists, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for ci in range(k):
            pts = pixels_lab[labels == ci]
            if len(pts) > 0:
                centroids[ci] = pts.mean(axis=0)

    clusters = []
    for ci in range(k):
        mask = labels == ci
        count = int(np.sum(mask))
        if count == 0:
            continue
        mean_rgb = tuple(round(float(v)) for v in pixels_rgb[mask].mean(axis=0))
        mean_lab = tuple(round(float(v), 1) for v in pixels_lab[mask].mean(axis=0))
        clusters.append({"count": count, "rgb": mean_rgb, "lab": mean_lab})

    clusters.sort(key=lambda c: c["count"], reverse=True)

    # Merge very close Lab clusters (Delta-E < 12) so single-color clothes stay clean
    merged: list[dict[str, Any]] = []
    for c in clusters:
        placed = False
        for m in merged:
            de = math.dist(c["lab"], m["lab"])
            if de < 12.5:
                tot = m["count"] + c["count"]
                m["rgb"] = tuple(round((m["rgb"][i] * m["count"] + c["rgb"][i] * c["count"]) / tot) for i in range(3))
                m["lab"] = tuple(round((m["lab"][i] * m["count"] + c["lab"][i] * c["count"]) / tot, 1) for i in range(3))
                m["count"] = tot
                placed = True
                break
        if not placed:
            merged.append(c)

    total = sum(m["count"] for m in merged) or 1
    palette = []
    for m in merged:
        ratio = round(m["count"] / total, 2)
        if ratio < 0.05 and len(palette) >= 1:
            continue
        meta = classify_color_zh(m["rgb"], m["lab"])
        palette.append(
            {
                "name": meta["name"],
                "hex": rgb_to_hex(m["rgb"]),
                "lab": list(m["lab"]),
                "ratio": ratio,
                "lightness_tier": meta["lightness_tier"],
                "saturation_tier": meta["saturation_tier"],
                "is_neutral": meta["is_neutral"],
                "hue_deg": meta["hue_deg"],
                "chroma": meta["chroma"],
            }
        )

    # Renormalize ratios to sum cleanly to 1.0
    if palette:
        s_ratio = sum(p["ratio"] for p in palette)
        if s_ratio > 0:
            for p in palette:
                p["ratio"] = round(p["ratio"] / s_ratio, 2)
    return palette


def process_uploaded_garment(
    raw_bytes: bytes,
    item_dir: Path,
    cutout_mode: str = "auto",
) -> dict[str, Any]:
    """Save EXIF-stripped original, cutout PNG, thumbnail WebP, and compute masked Lab palette."""
    item_dir.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256(raw_bytes).hexdigest()[:12]

    img = Image.open(io.BytesIO(raw_bytes))
    img = ImageOps.exif_transpose(img).convert("RGBA")

    # Limit massive phone images to 1600px max side for snappy local I/O
    if max(img.size) > 1600:
        img.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

    # Save EXIF-stripped original JPEG
    orig_path = item_dir / "original.jpg"
    img.convert("RGB").save(orig_path, format="JPEG", quality=90)

    used_mode = cutout_mode
    cutout_img = img
    if cutout_mode == "rembg" and _rembg_available():
        from rembg import remove  # type: ignore

        buf = io.BytesIO()
        img.save(buf, format="PNG")
        cutout_img = Image.open(io.BytesIO(remove(buf.getvalue()))).convert("RGBA")
        used_mode = "rembg"
    elif cutout_mode in ("auto", "border"):
        if cutout_mode == "auto" and _rembg_available():
            from rembg import remove  # type: ignore

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            cutout_img = Image.open(io.BytesIO(remove(buf.getvalue()))).convert("RGBA")
            used_mode = "rembg"
        else:
            cutout_img = _border_flood_cutout(img)
            used_mode = "border"
    else:
        used_mode = "original"

    framed = frame_transparent_garment(cutout_img, canvas_size=960, occupancy=0.86)
    cutout_path = item_dir / "cutout.png"
    framed.save(cutout_path, format="PNG", optimize=True)

    thumb = framed.copy()
    thumb.thumbnail((360, 360), Image.Resampling.LANCZOS)
    thumb_path = item_dir / "thumb.webp"
    thumb.save(thumb_path, format="WEBP", quality=86)

    palette = extract_masked_palette(framed, k=3)
    cutout_arr = np.array(framed)
    transparent_ratio = round(float(np.mean(cutout_arr[..., 3] < 16)), 2)

    return {
        "sha": sha,
        "cutout_mode": used_mode,
        "transparent_ratio": transparent_ratio,
        "palette": palette,
        "files": {
            "original": "original.jpg",
            "cutout": "cutout.png",
            "thumbnail": "thumb.webp",
        },
    }
