"""Extract timestamped keyframes and readable contact sheets from a fashion video.

Usage:
    uv run --with opencv-python-headless --with pillow python scripts/extract_video_evidence.py \
        --video "<path-to-mp4>" \
        --out "knowledge/sources/video_001" \
        --interval 2.0
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont


def fmt_ts(seconds: float) -> str:
    total = int(round(seconds))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


def extract_frames(video_path: Path, out_dir: Path, interval: float, grid_cols: int, grid_rows: int) -> dict:
    frames_dir = out_dir / "frames"
    sheets_dir = out_dir / "contact_sheets"
    frames_dir.mkdir(parents=True, exist_ok=True)
    sheets_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    duration = frame_count / fps if fps > 0 else 0.0

    step = max(1, int(round(fps * interval)))
    records = []
    idx = 0

    while True:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            break
        ts = idx / fps
        fname = f"f_{len(records):04d}_{int(round(ts)):04d}s.jpg"
        fpath = frames_dir / fname
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        Image.fromarray(rgb).save(fpath, format="JPEG", quality=88)
        records.append({
            "index": len(records),
            "frame_no": idx,
            "seconds": round(ts, 2),
            "timestamp": fmt_ts(ts),
            "file": f"frames/{fname}",
        })
        idx += step
        if frame_count and idx >= frame_count:
            break

    cap.release()

    # Build crisp contact sheets (preserve full portrait aspect ratio so Chinese subtitles stay readable)
    per_sheet = grid_cols * grid_rows
    num_sheets = math.ceil(len(records) / per_sheet) if records else 0
    tile_w = 360
    tile_h = int(round(tile_w * (height / width))) if width > 0 else 640
    header_h = 28
    pad = 8

    sheet_manifest = []
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()

    for s in range(num_sheets):
        batch = records[s * per_sheet : (s + 1) * per_sheet]
        sheet_w = grid_cols * tile_w + (grid_cols + 1) * pad
        sheet_h = grid_rows * (tile_h + header_h) + (grid_rows + 1) * pad
        canvas = Image.new("RGB", (sheet_w, sheet_h), (24, 24, 28))
        draw = ImageDraw.Draw(canvas)

        for pos, rec in enumerate(batch):
            r, c = divmod(pos, grid_cols)
            x = pad + c * (tile_w + pad)
            y = pad + r * (tile_h + header_h + pad)
            label = f"#{rec['index']:03d}  {rec['timestamp']} ({int(round(rec['seconds']))}s)"
            draw.rectangle([x, y, x + tile_w, y + header_h], fill=(38, 38, 46))
            draw.text((x + 8, y + 4), label, fill=(245, 245, 245), font=font)

            img = Image.open(out_dir / rec["file"]).convert("RGB")
            img = img.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
            canvas.paste(img, (x, y + header_h))

        sname = f"sheet_{s + 1:02d}_{batch[0]['timestamp'].replace(':', '')}-{batch[-1]['timestamp'].replace(':', '')}.jpg"
        spath = sheets_dir / sname
        canvas.save(spath, quality=88)
        sheet_manifest.append({
            "sheet": f"contact_sheets/{sname}",
            "start": batch[0]["timestamp"],
            "end": batch[-1]["timestamp"],
            "frame_indices": [b["index"] for b in batch],
        })

    meta = {
        "video_path": str(video_path),
        "duration_seconds": round(duration, 2),
        "duration_hms": fmt_ts(duration),
        "fps": round(fps, 3),
        "resolution": [width, height],
        "sample_interval_seconds": interval,
        "total_frames_extracted": len(records),
        "total_contact_sheets": len(sheet_manifest),
        "contact_sheets": sheet_manifest,
        "frames": records,
    }
    (out_dir / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--cols", type=int, default=4)
    parser.add_argument("--rows", type=int, default=3)
    args = parser.parse_args()

    meta = extract_frames(Path(args.video), Path(args.out), args.interval, args.cols, args.rows)
    print(json.dumps({
        "duration": meta["duration_hms"],
        "resolution": meta["resolution"],
        "frames": meta["total_frames_extracted"],
        "contact_sheets": meta["total_contact_sheets"],
        "manifest": str(Path(args.out) / "manifest.json"),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
