"""3:4 flat lays and exact alpha-weighted visible pixel accounting."""

import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageFilter

from image_ops import _rgb_to_lab, classify_color_zh, rgb_to_hex
from rule_engine import (
    PROJECT_ROOT,
    WORN_AREA_WEIGHT,
    _layer_role,
    _primary_color,
    auto_place_items,
)

W, H = 1080, 1440
DATA = PROJECT_ROOT / "data"


def swatch(hex_color):
    rgb = ImageColor.getrgb(hex_color)
    lab = _rgb_to_lab(np.array(rgb)).tolist()
    return dict(classify_color_zh(rgb, lab), hex=hex_color, lab=lab, ratio=1.0)


def _asset(item, roots):
    assets = item.get("assets") or {}
    for key in ("cutout", "thumbnail", "original"):
        url = assets.get(key) or ""
        for prefix, root in roots.items():
            if url.startswith(prefix):
                path = root / url[len(prefix) :]
                if path.is_file() and path.resolve().is_relative_to(root.resolve()):
                    return path
    return None


@lru_cache(maxsize=36)
def _piece(path, stamp, width, rotation):
    with Image.open(path) as original:
        height = round(original.height * width / original.width)
        if not 1 <= height <= H * 3:
            raise ValueError("图片长宽比异常")
        im = original.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
    if rotation:
        im = im.rotate(-rotation, resample=Image.Resampling.BICUBIC, expand=True)
    return im


def _palette(pixels):
    """Merge close RGB bins, retaining each pixel's exact contribution to coverage."""
    groups = []
    for code, weight in sorted(pixels.items(), key=lambda p: -p[1][0]):
        mass, *channels = weight
        if mass <= 0:
            continue
        rgb = np.array(channels) / mass
        lab = _rgb_to_lab(rgb)
        target = next((g for g in groups if np.linalg.norm(g[0] - lab) < 15), None)
        if target is None and len(groups) < 8:
            groups.append([lab, mass, np.array(channels)])
        else:
            if target is None:
                target = min(groups, key=lambda g: np.linalg.norm(g[0] - lab))
            target[1] += mass
            target[2] += channels
    return [
        (rgb_to_hex(tuple(np.rint(total / mass))), mass) for _, mass, total in groups
    ]


def ratios(weighted):
    merged = defaultdict(float)
    for color, mass in weighted:
        merged[color] += mass
    total = sum(merged.values()) or 1
    out = {"base": [], "bridge": [], "accent": []}
    temps = set()
    for n, (color, mass) in enumerate(
        sorted(merged.items(), key=lambda pair: -pair[1])
    ):
        s = swatch(color)
        ratio = mass / total
        role = "base" if not n else "bridge" if n == 1 or ratio > 0.15 else "accent"
        out[role].append({"name": s["name"], "hex": color, "ratio": round(ratio, 6)})
        if ratio > 0.14 and s["chroma"] >= 23:
            temps.add("cool" if 115 <= s["hue_deg"] < 315 else "warm")
    out["temp"] = "split" if len(temps) > 1 else next(iter(temps), "bridged")
    return out


def metadata_ratios(items):
    return ratios(
        [
            (
                s.get("hex", "#888888"),
                WORN_AREA_WEIGHT.get(_layer_role(i), 0.12) * s.get("ratio", 1),
            )
            for i in items
            for s in i.get("appearance", {}).get("palette") or [_primary_color(i)]
        ]
    )


def render_collage(
    items, cid=None, *, output_dir=None, placements=None, roots=None, display=False
):
    placements = placements or auto_place_items(items)
    roots = roots or {
        "/media/": DATA / "items",
        "/wishlist-media/": DATA / "wishlist_assets",
    }
    lookup = {i["id"]: i for i in items}
    canvas = Image.new("RGB", (W, H), "#F4F1EA") if cid or display else None
    layers = []
    for p in sorted(placements, key=lambda row: row["z"]):
        item = lookup[p["item_id"]]
        path = _asset(item, roots)
        if not path:
            continue
        try:
            im = _piece(
                path,
                path.stat().st_mtime_ns,
                round(W * 0.43 * p["scale"]),
                p["rotation"],
            )
        except (OSError, ValueError, Image.DecompressionBombError):
            continue
        x, y = round(W * p["x"] - im.width / 2), round(H * p["y"] - im.height / 2)
        if canvas:
            shadow = (
                im.getchannel("A")
                .filter(ImageFilter.GaussianBlur(17))
                .point(lambda v: v * 0.2)
            )
            canvas.paste(
                (40, 30, 20), (x, y + 16, x + im.width, y + im.height + 16), shadow
            )
            canvas.paste(im, (x, y), im)
        box = (max(0, -x), max(0, -y), min(im.width, W - x), min(im.height, H - y))
        if box[2] > box[0] and box[3] > box[1]:
            layers.append((item["id"], max(x, 0), max(y, 0), im.crop(box)))
    if cid:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", cid):
            raise ValueError("无效验收编号")
        folder = Path(output_dir or DATA / "critic_renders")
        folder.mkdir(parents=True, exist_ok=True)
        canvas.save(folder / f"{cid}_critic.jpg", quality=94)
        canvas.save(folder / f"{cid}.jpg", quality=90)
    if display:
        return canvas
    transmission = np.ones((H, W), np.float32)
    pixels = defaultdict(lambda: np.zeros(4))
    visible = {}
    boxes = {}
    geometry = {}
    for iid, x, y, im in reversed(layers):
        region = transmission[y : y + im.height, x : x + im.width]
        rgba = np.asarray(im)
        alpha = rgba[:, :, 3].astype(np.float32) / 255
        weight = alpha * region
        region *= 1 - alpha
        visible[iid] = float(weight.sum())
        mask = weight > 0
        if not mask.any():
            continue
        x0, y0, x1, y1 = Image.fromarray(mask).getbbox()
        boxes[iid] = [(x + x0) / W, (y + y0) / H, (x1 - x0) / W, (y1 - y0) / H]
        # Estimate taper from alpha, excluding anti-aliased fringes and cropped rows.
        # The upper band samples cloth around the neckline, not the paper in its opening.
        y0a, y1a = y0, y1
        opaque = np.flatnonzero((alpha > 0.5).any(axis=1))
        if len(opaque) > 8:
            y0a, y1a = opaque[0], opaque[-1] + 1
        height = y1a - y0a
        widths = (alpha[y0a:y1a] > 0.5).sum(axis=1)
        knee = widths[int(0.49 * height) : int(0.65 * height)]
        hem = widths[int(0.82 * height) : int(0.93 * height)]
        stats = {"exposure": visible[iid] / max(float(alpha.sum()), 1)}
        if knee.size and hem.size and np.median(knee) > 0:
            stats["hem_to_knee"] = float(np.median(hem) / np.median(knee))
        band = slice(y0a, y0a + max(1, int(0.23 * height)))
        band_weight = weight[band]
        if band_weight.sum() > 5:
            rgb = np.average(
                rgba[band, :, :3].reshape(-1, 3), weights=band_weight.ravel(), axis=0
            )
            stats["upper_lightness"] = float(_rgb_to_lab(rgb)[0])
        geometry[iid] = stats
        r, g, b = rgba[mask, :3].astype(np.int32).T
        w = weight[mask]
        code = ((r >> 5) << 6) + ((g >> 5) << 3) + (b >> 5)
        hist = np.stack(
            [np.bincount(code, v) for v in (w, w * r, w * g, w * b)], axis=1
        )
        for key in np.flatnonzero(hist[:, 0]):
            pixels[key] += hist[key]
    return {
        "color_ratio": ratios(_palette(pixels)) if pixels else metadata_ratios(items),
        "visible": visible,
        "boxes": boxes,
        "geometry": geometry,
        "placements": placements,
    }
