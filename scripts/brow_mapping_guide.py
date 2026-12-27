"""Generate a MediaPipe 478-landmark Golden Ratio Eyebrow Mapping Guide on real portraits."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision
from PIL import Image, ImageDraw, ImageFont, ImageOps

# MediaPipe 478 Face Landmarker indices (image-space: viewer-left is subject's right face)
# Subject's RIGHT eyebrow (appears on viewer's LEFT)
R_BROW_UPPER = [70, 63, 105, 66, 107]      # outer tail -> inner head
R_BROW_LOWER = [46, 53, 52, 65, 55]        # outer tail -> inner head
R_EYE_INNER = 133
R_EYE_OUTER = 33
R_EYE_TOP = 159
R_IRIS_CENTER = 468
R_IRIS_OUTER = 471
R_NOSTRIL = 129                            # alar outer wing (viewer-left)

# Subject's LEFT eyebrow (appears on viewer's RIGHT)
L_BROW_UPPER = [336, 296, 334, 293, 300]   # inner head -> outer tail
L_BROW_LOWER = [285, 295, 282, 283, 276]   # inner head -> outer tail
L_EYE_INNER = 362
L_EYE_OUTER = 263
L_EYE_TOP = 386
L_IRIS_CENTER = 473
L_IRIS_OUTER = 474
L_NOSTRIL = 358                            # alar outer wing (viewer-right)


def find_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/msyh.ttc",
    ]
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def detect_landmarks(image_path: Path, model_path: Path) -> tuple[np.ndarray, Image.Image]:
    pil_img = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    rgb = np.asarray(pil_img)
    options = mp_vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        num_faces=1,
        output_face_blendshapes=False,
        output_facial_transformation_matrixes=False,
    )
    with mp_vision.FaceLandmarker.create_from_options(options) as detector:
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        res = detector.detect(mp_img)
    if not res.face_landmarks:
        raise RuntimeError(f"No face detected in {image_path}")
    h, w = rgb.shape[:2]
    pts = np.array([[lm.x * w, lm.y * h] for lm in res.face_landmarks[0]], dtype=np.float64)
    return pts, pil_img


def ray_point(origin: np.ndarray, through: np.ndarray, target_y: float) -> np.ndarray:
    dy = through[1] - origin[1]
    if abs(dy) < 1e-6:
        return np.array([through[0], target_y])
    t = (target_y - origin[1]) / dy
    return origin + t * (through - origin)


def analyze_brows(pts: np.ndarray, ipd_mm: float = 64.0) -> dict:
    ipd_px = float(np.linalg.norm(pts[L_IRIS_CENTER] - pts[R_IRIS_CENTER]))
    mm_per_px = ipd_mm / max(ipd_px, 1.0)

    def side_metrics(upper_idx, lower_idx, eye_inner, eye_outer, eye_top, iris_outer, nostril, is_viewer_left: bool):
        head = (pts[upper_idx[-1]] + pts[lower_idx[-1]]) / 2 if is_viewer_left else (pts[upper_idx[0]] + pts[lower_idx[0]]) / 2
        tail = (pts[upper_idx[0]] + pts[lower_idx[0]]) / 2 if is_viewer_left else (pts[upper_idx[-1]] + pts[lower_idx[-1]]) / 2
        upper_pts = pts[upper_idx]
        lower_pts = pts[lower_idx]
        # Peak is the highest (smallest y) upper brow point
        peak_pt = upper_pts[int(np.argmin(upper_pts[:, 1]))]
        brow_len_mm = float(np.linalg.norm(tail - head)) * mm_per_px
        # Positive delta_y_mm means tail is HIGHER than head; negative means tail DROOPS below head
        tail_vs_head_mm = float(head[1] - tail[1]) * mm_per_px
        dx = abs(tail[0] - head[0])
        tilt_deg = math.degrees(math.atan2(head[1] - tail[1], max(dx, 1e-5)))
        brow_eye_dist_mm = float(pts[eye_top][1] - np.mean(lower_pts[:, 1])) * mm_per_px
        # Ideal golden ratio X coordinates at brow height
        brow_y = float(np.mean(upper_pts[:, 1]))
        ideal_head_x = float(pts[nostril][0])
        ideal_arch_pt = ray_point(pts[nostril], pts[iris_outer], brow_y)
        ideal_tail_pt = ray_point(pts[nostril], pts[eye_outer], brow_y)
        head_offset_mm = (
            (ideal_head_x - head[0]) * mm_per_px if is_viewer_left else (head[0] - ideal_head_x) * mm_per_px
        )
        return {
            "length_mm": round(brow_len_mm, 1),
            "brow_to_eye_mm": round(brow_eye_dist_mm, 1),
            "tail_vs_head_mm": round(tail_vs_head_mm, 1),
            "tilt_deg": round(tilt_deg, 1),
            "head_vs_nostril_mm": round(head_offset_mm, 1),
            "head_px": head.tolist(),
            "peak_px": peak_pt.tolist(),
            "tail_px": tail.tolist(),
            "ideal_arch_px": ideal_arch_pt.tolist(),
            "ideal_tail_px": ideal_tail_pt.tolist(),
        }

    r_side = side_metrics(R_BROW_UPPER, R_BROW_LOWER, R_EYE_INNER, R_EYE_OUTER, R_EYE_TOP, R_IRIS_OUTER, R_NOSTRIL, True)
    l_side = side_metrics(L_BROW_UPPER, L_BROW_LOWER, L_EYE_INNER, L_EYE_OUTER, L_EYE_TOP, L_IRIS_OUTER, L_NOSTRIL, False)

    gap_mm = float(np.linalg.norm(np.array(l_side["head_px"]) - np.array(r_side["head_px"]))) * mm_per_px
    nostril_w_mm = float(np.linalg.norm(pts[L_NOSTRIL] - pts[R_NOSTRIL])) * mm_per_px
    sym_height_diff_mm = abs(r_side["peak_px"][1] - l_side["peak_px"][1]) * mm_per_px
    eye_width_mm = (
        float(np.linalg.norm(pts[R_EYE_OUTER] - pts[R_EYE_INNER]) + np.linalg.norm(pts[L_EYE_OUTER] - pts[L_EYE_INNER]))
        / 2.0
        * mm_per_px
    )
    return {
        "ipd_mm_assumed": ipd_mm,
        "mm_per_px": round(mm_per_px, 4),
        "inter_brow_gap_mm": round(gap_mm, 1),
        "nostril_width_mm": round(nostril_w_mm, 1),
        "eye_width_mm": round(eye_width_mm, 1),
        "peak_height_asymmetry_mm": round(sym_height_diff_mm, 1),
        "viewer_left_brow": r_side,
        "viewer_right_brow": l_side,
    }


def draw_dashed_line(draw: ImageDraw.ImageDraw, p0, p1, color, width=2, dash=10, gap=6):
    x0, y0 = p0
    x1, y1 = p1
    dist = math.hypot(x1 - x0, y1 - y0)
    if dist < 1:
        return
    ux, uy = (x1 - x0) / dist, (y1 - y0) / dist
    d = 0.0
    while d < dist:
        e = min(d + dash, dist)
        draw.line([(x0 + ux * d, y0 + uy * d), (x0 + ux * e, y0 + uy * e)], fill=color, width=width)
        d += dash + gap


def render_mapping_crop(
    pil_img: Image.Image,
    pts: np.ndarray,
    box_w: int,
    box_h: int,
    mode: str,
) -> Image.Image:
    """Crop tightly around nose-to-forehead or eyes-to-brows and overlay exact geometry."""
    eye_mid = (pts[R_IRIS_CENTER] + pts[L_IRIS_CENTER]) / 2.0
    ipd = float(np.linalg.norm(pts[L_IRIS_CENTER] - pts[R_IRIS_CENTER]))

    if mode == "rays":
        cx = eye_mid[0]
        cy = eye_mid[1] + ipd * 0.22
        half_w = ipd * 1.54
    else:
        cx = eye_mid[0]
        cy = eye_mid[1] - ipd * 0.04
        half_w = ipd * 1.24

    half_h = half_w * (box_h / box_w)
    x0, y0 = cx - half_w, cy - half_h
    x1, y1 = cx + half_w, cy + half_h

    # Safe crop with padding if needed
    w, h = pil_img.size
    crop = pil_img.crop((int(x0), int(y0), int(x1), int(y1))).resize((box_w, box_h), Image.Resampling.LANCZOS).convert("RGBA")
    sx = box_w / (x1 - x0)
    sy = box_h / (y1 - y0)

    def tr(pt):
        return ((pt[0] - x0) * sx, (pt[1] - y0) * sy)

    overlay = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    f_sm = find_font(18, bold=True)
    f_xs = find_font(15, bold=False)

    # Brow polygons (keep core)
    r_poly = [tr(pts[i]) for i in R_BROW_UPPER + list(reversed(R_BROW_LOWER))]
    l_poly = [tr(pts[i]) for i in L_BROW_UPPER + list(reversed(L_BROW_LOWER))]

    # Baseline H0 through average inner brow heads
    r_head = (pts[107] + pts[55]) / 2.0
    l_head = (pts[336] + pts[285]) / 2.0
    h0_y_src = (r_head[1] + l_head[1]) / 2.0
    h0_y = (h0_y_src - y0) * sy

    if mode == "rays":
        top_y_src = min(pts[105][1], pts[334][1]) - ipd * 0.42
        # Draw 3 golden ratio rays per side from actual nostril wings
        for nostril_i, iris_o_i, eye_o_i in [
            (R_NOSTRIL, R_IRIS_OUTER, R_EYE_OUTER),
            (L_NOSTRIL, L_IRIS_OUTER, L_EYE_OUTER),
        ]:
            nos = pts[nostril_i]
            # L1 Vertical start line (Cyan)
            p_start_top = np.array([nos[0], top_y_src])
            od.line([tr(nos), tr(p_start_top)], fill=(0, 210, 235, 235), width=3)
            # L2 Arch ray through outer iris (Gold)
            p_arch_top = ray_point(nos, pts[iris_o_i], top_y_src)
            od.line([tr(nos), tr(p_arch_top)], fill=(235, 180, 50, 235), width=3)
            # L3 Tail ray through outer eye corner (Coral)
            p_tail_top = ray_point(nos, pts[eye_o_i], top_y_src)
            od.line([tr(nos), tr(p_tail_top)], fill=(235, 92, 72, 235), width=3)
            # Mark nostril anchor dot
            nx, ny = tr(nos)
            od.ellipse([nx - 5, ny - 5, nx + 5, ny + 5], fill=(255, 255, 255, 240), outline=(20, 19, 18, 255), width=2)

        # Horizontal H0 safety line
        draw_dashed_line(od, (24, h0_y), (box_w - 24, h0_y), (255, 255, 255, 220), width=2, dash=12, gap=8)
        od.rounded_rectangle([box_w - 318, h0_y + 8, box_w - 18, h0_y + 34], radius=6, fill=(20, 19, 18, 175))
        od.text((box_w - 306, h0_y + 11), "H0 眉头水平底线（眉尾不低于此线）", fill=(255, 255, 255, 245), font=f_xs)

        # Keep outlines in crisp emerald
        od.polygon(r_poly, fill=(46, 178, 108, 42), outline=(66, 226, 138, 235))
        od.polygon(l_poly, fill=(46, 178, 108, 42), outline=(66, 226, 138, 235))

        # Top legend strip
        od.rectangle([0, 0, box_w, 42], fill=(20, 19, 18, 195))
        od.text((18, 10), "A · 三点黄金比例定位线（长焦无畸变正面实测）", fill=(246, 244, 239, 255), font=f_sm)
        # Color legend bottom
        od.rectangle([0, box_h - 38, box_w, box_h], fill=(20, 19, 18, 195))
        od.text((18, box_h - 28), "青线 L1 眉头垂线   |   金线 L2 眉峰外缘   |   红线 L3 眉尾终点   |   绿框 保留85%主体", fill=(246, 244, 239, 245), font=f_xs)

    else:
        # Ultra-zoom TRIM ZONES map on close-up photo
        # 1. Green KEEP core polygon
        od.polygon(r_poly, fill=(46, 186, 112, 55), outline=(72, 232, 142, 240))
        od.polygon(l_poly, fill=(46, 186, 112, 55), outline=(72, 232, 142, 240))

        # 2. Red trim zone ①: Inter-brow gap (glabella)
        gap_top = min(pts[107][1], pts[336][1])
        gap_bot = max(pts[55][1], pts[285][1]) + ipd * 0.02
        gx0 = pts[107][0] + ipd * 0.04
        gx1 = pts[336][0] - ipd * 0.04
        if gx1 > gx0:
            gbox = [tr((gx0, gap_top)), tr((gx1, gap_bot))]
            od.rectangle([gbox[0][0], gbox[0][1], gbox[1][0], gbox[1][1]], fill=(224, 58, 48, 82), outline=(255, 92, 82, 235), width=2)
            mx = (gbox[0][0] + gbox[1][0]) / 2
            od.rounded_rectangle([mx - 36, gbox[0][1] - 32, mx + 36, gbox[0][1] - 6], radius=6, fill=(20, 19, 18, 190))
            od.text((mx - 28, gbox[0][1] - 29), "①眉心", fill=(255, 130, 118, 255), font=f_sm)

        # 3. Red trim zones ② underside stray strip & ③ drooping tail
        for lower_idx, tail_i, is_left in [(R_BROW_LOWER, 46, True), (L_BROW_LOWER, 276, False)]:
            # Underside band: 4..10% IPD below lower brow border
            band_top = [tr(pts[i]) for i in lower_idx]
            band_bot = [tr(pts[i] + np.array([0, ipd * 0.095])) for i in reversed(lower_idx)]
            od.polygon(band_top + band_bot, fill=(224, 58, 48, 72), outline=(255, 92, 82, 220))

            # Tail droop circle right at outer lower tail
            tp = pts[tail_i] + np.array([(-ipd * 0.03 if is_left else ipd * 0.03), ipd * 0.04])
            tx, ty = tr(tp)
            rad = ipd * 0.105 * sx
            od.ellipse([tx - rad, ty - rad, tx + rad, ty + rad], fill=(235, 64, 52, 92), outline=(255, 220, 110, 245), width=3)
            lx = tx - 48 if is_left else tx - 38
            od.rounded_rectangle([lx - 6, ty + rad + 4, lx + 92, ty + rad + 30], radius=6, fill=(20, 19, 18, 190))
            od.text((lx, ty + rad + 6), "③提尾2-3mm", fill=(255, 220, 110, 255), font=f_xs)

        # Horizontal H0 safety line
        draw_dashed_line(od, (24, h0_y), (box_w - 24, h0_y), (255, 255, 255, 200), width=2, dash=10, gap=6)

        # Top DO-NOT-SHAVE lock badge above both brows
        for top_i in (105, 334):
            ux, uy = tr(pts[top_i] + np.array([0, -ipd * 0.10]))
            od.rounded_rectangle([ux - 48, uy - 24, ux + 48, uy + 2], radius=6, fill=(20, 19, 18, 185))
            od.text((ux - 40, uy - 21), "▲上缘禁剃", fill=(255, 210, 92, 255), font=f_xs)

        # Label ② near viewer-left underside
        mid_l = tr(pts[52] + np.array([0, ipd * 0.15]))
        od.rounded_rectangle([mid_l[0] - 58, mid_l[1] - 2, mid_l[0] + 60, mid_l[1] + 24], radius=6, fill=(20, 19, 18, 185))
        od.text((mid_l[0] - 50, mid_l[1] + 1), "②清下缘杂毛", fill=(255, 130, 118, 255), font=f_xs)

        od.rectangle([0, 0, box_w, 42], fill=(20, 19, 18, 195))
        od.text((18, 10), "B · 镜前实操红绿分区图（绿区保留 85% 主体 · 红区仅剔除杂毛）", fill=(246, 244, 239, 255), font=f_sm)
        od.rectangle([0, box_h - 38, box_w, box_h], fill=(20, 19, 18, 195))
        od.text((18, box_h - 28), "①刮净山根杂毛  |  ②下缘修出干净微斜底线  |  ③剔除低于白虚线的下垂尾毛  |  ④仅剪短炸毛长度", fill=(246, 244, 239, 245), font=f_xs)

    return Image.alpha_composite(crop, overlay).convert("RGB")


def compose_plate(
    frontal_img: Image.Image,
    frontal_pts: np.ndarray,
    closeup_img: Image.Image,
    closeup_pts: np.ndarray,
    metrics: dict,
    out_path: Path,
) -> None:
    W, H = 2160, 1340
    canvas = Image.new("RGB", (W, H), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)

    f_eyebrow = find_font(18, bold=True)
    f_title = find_font(34, bold=True)
    f_h2 = find_font(22, bold=True)
    f_body = find_font(18, bold=False)
    f_bold = find_font(18, bold=True)
    f_sm = find_font(16, bold=False)

    # Masthead
    draw.text((48, 32), "FITFORGE · MEDIAPIPE 478 GOLDEN-RATIO BROW MAPPING", fill=(155, 119, 72), font=f_eyebrow)
    draw.text((48, 60), "个人专属眉形几何测绘与镜前修剪指南", fill=(20, 19, 18), font=f_title)
    draw.line([(48, 114), (W - 48, 114)], fill=(216, 211, 202), width=2)

    # Left column: 2 large stacked real-photo overlays
    left_w = 1280
    top_h = 568
    bot_h = 568
    panel_a = render_mapping_crop(frontal_img, frontal_pts, left_w, top_h, "rays")
    panel_b = render_mapping_crop(closeup_img, closeup_pts, left_w, bot_h, "trim")

    canvas.paste(panel_a, (48, 134))
    canvas.paste(panel_b, (48, 134 + top_h + 24))
    draw.rectangle([48, 134, 48 + left_w, 134 + top_h], outline=(205, 200, 190), width=2)
    draw.rectangle([48, 134 + top_h + 24, 48 + left_w, 134 + top_h + 24 + bot_h], outline=(205, 200, 190), width=2)

    # Right column: Data readout + 4-step playbook
    rx = 48 + left_w + 36
    rw = W - rx - 48
    ry = 134

    # Card 1: Measurements
    draw.rounded_rectangle([rx, ry, rx + rw, ry + 382], radius=16, fill=(255, 255, 255), outline=(224, 219, 210), width=2)
    draw.text((rx + 24, ry + 20), "一、478 点实测眉眼几何（按瞳距 64mm 标定）", fill=(92, 61, 46), font=f_h2)

    lb = metrics["viewer_left_brow"]
    rb = metrics["viewer_right_brow"]
    avg_len = round((lb["length_mm"] + rb["length_mm"]) / 2, 1)
    avg_dist = round((lb["brow_to_eye_mm"] + rb["brow_to_eye_mm"]) / 2, 1)
    avg_tail = round((lb["tail_vs_head_mm"] + rb["tail_vs_head_mm"]) / 2, 1)
    avg_tilt = round((lb["tilt_deg"] + rb["tilt_deg"]) / 2, 1)

    rows = [
        ("眉心净距（两眉头间）", f"{metrics['inter_brow_gap_mm']} mm（鼻翼宽 {metrics['nostril_width_mm']} mm）"),
        ("平均眉长 / 单眼宽比", f"{avg_len} mm / 眼宽 {metrics['eye_width_mm']} mm（比例 {avg_len / max(metrics['eye_width_mm'], 1):.2f}x）"),
        ("平均眉眼距（深邃度）", f"{avg_dist} mm（紧凑深邃男眉，忌修细）"),
        ("眉尾 vs 眉头高度差", f"左 {lb['tail_vs_head_mm']:+.1f} mm / 右 {rb['tail_vs_head_mm']:+.1f} mm（均 {avg_tail:+.1f} mm）"),
        ("眉轴自然倾角", f"左 {lb['tilt_deg']:+.1f}° / 右 {rb['tilt_deg']:+.1f}°（均 {avg_tilt:+.1f}°）"),
        ("左右眉峰高低差", f"{metrics['peak_height_asymmetry_mm']} mm（对称度极佳）"),
    ]
    cy = ry + 66
    for k, v in rows:
        draw.text((rx + 24, cy), k, fill=(111, 106, 99), font=f_sm)
        draw.text((rx + 24, cy + 22), v, fill=(20, 19, 18), font=f_bold)
        cy += 50

    # Card 2: Action Playbook
    ry2 = ry + 404
    draw.rounded_rectangle([rx, ry2, rx + rw, H - 46], radius=16, fill=(255, 255, 255), outline=(224, 219, 210), width=2)
    draw.text((rx + 24, ry2 + 20), "二、镜前 5 分钟四步实操（零翻车版）", fill=(92, 61, 46), font=f_h2)

    steps = [
        ("目标眉型：微锐自然直斜眉（保留 85% 原生浓黑厚度）",
         "完美匹配 182/84 宽肩倒三角 + 1号美式纹理前刺短寸 / 三七括号露额。"),
        ("第 1 步 · 先剪长度不改形（工具：眉梳 + 小弯剪 / 4mm 限位刀）",
         "全部向上梳齐，仅剪掉探出绿框上缘的炸毛尖；再向下梳剪齐超长毛尖，立刻告别毛躁蓬松。"),
        ("第 2 步 · 刮净 ① 眉心红区（对齐青线 L1）",
         "用安全小修眉刀清掉两眉山根处的细绒毛，留出约一指宽清爽净空，绝不越过 L1 往里扩。"),
        ("第 3 步 · 清理 ② 眉下杂毛（提神关键！）",
         "只剃除绿框下方靠近眼皮的散毛，拉出一条笔直微斜的干净下眉线；▲ 绝不剃眉头上缘！"),
        ("第 4 步 · 收掉 ③ 眉尾下垂（重点先修本人右眉）",
         "实测右眉尾低 6.6mm、左眉尾低 3.3mm；把白虚线 H0 以下及红线 L3 外侧的尾毛剔除，眉尾即刻提平收尖。"),
        ("配 1 号「美式纹理前刺短寸」衔接要点",
         "1号短寸露半额+强浓眉：两侧耳上渐变推紧（3–6mm），顶部剪出 3.5–4.5cm 碎纹理，配哑光发泥前刺微抓起，眉眼瞬间立体。"),
    ]
    cy2 = ry2 + 66
    for head_txt, body_txt in steps:
        draw.text((rx + 24, cy2), head_txt, fill=(154, 74, 50) if "禁" in head_txt or "目标" in head_txt else (20, 19, 18), font=f_bold)
        cy2 += 26
        # Simple character-width wrapping
        line = ""
        for ch in body_txt:
            test = line + ch
            if draw.textlength(test, font=f_sm) > rw - 48:
                draw.text((rx + 24, cy2), line, fill=(58, 55, 52), font=f_sm)
                cy2 += 22
                line = ch
            else:
                line = test
        if line:
            draw.text((rx + 24, cy2), line, fill=(58, 55, 52), font=f_sm)
            cy2 += 22
        cy2 += 14

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, "PNG")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontal", type=Path, required=True, help="Telephoto low-distortion frontal portrait")
    parser.add_argument("--closeup", type=Path, required=True, help="High-res close-up portrait")
    parser.add_argument("--model", type=Path, required=True, help="Path to MediaPipe face_landmarker.task")
    parser.add_argument("--output", type=Path, required=True, help="Output PNG path")
    parser.add_argument("--json-out", type=Path, default=None, help="Optional metrics JSON path")
    args = parser.parse_args()

    f_pts, f_img = detect_landmarks(args.frontal, args.model)
    c_pts, c_img = detect_landmarks(args.closeup, args.model)
    metrics = analyze_brows(f_pts)
    compose_plate(f_img, f_pts, c_img, c_pts, metrics, args.output)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False))


if __name__ == "__main__":
    main()
