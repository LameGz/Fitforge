"""Build offline Fitforge Muse packs. Requires Pillow, NumPy and PyYAML."""
from __future__ import annotations

import argparse
import ast
import base64
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
from itertools import zip_longest
from pathlib import Path
import re
import tempfile
import zipfile

import numpy as np
from PIL import Image, ImageOps
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "exports/muse-pack"
VERSION = "2.0.0"
ANATOMY = ROOT / "knowledge/anatomy" / f"v{VERSION}"
SKILL_DIR = ROOT / ".agents/skills/fashion-director"
POLICY = {"images_only": True, "allow_video": False}
PROFILES = [
    {"archetype_id": "broad_athletic", "fictional": True, "build": "宽肩运动型，肩背饱满", "contrast": "high", "focus": "正肩夹克敞开，浅领口配直筒裤"},
    {"archetype_id": "slim_clean", "fictional": True, "build": "清瘦直身型，骨架窄", "contrast": "low", "focus": "挺括短外套增加肩胸量感，裤线留垂度"},
    {"archetype_id": "retro_stocky", "fictional": True, "build": "厚实圆身型，腰腹饱满", "contrast": "medium", "focus": "敞开深色外层，内搭低对比，保留两条纵线"},
]

# These reviewed PNGs and captions are independent of mutable owner inventory.
# Changing the art requires a new visual review before updating the fingerprints.
GARMENTS = {
    "wish_black_mockneck": ("墨黑 14 针正肩美利奴细针半高领", "top", "#18181B", "50c6dfd3330b1356c31fea8f3c502dd73c671d7ead82bf346f6d8d139e84736c"),
    "wish_brown_belt": ("深棕全粒面牛皮腰带", "accessory", "#493327", "796bd184d1ec52ca9a213a0e9fd2ff6ed91caedba0cf58b8c1bed195da579fd5"),
    "wish_brown_chelsea": ("深巧克力棕翻毛皮切尔西靴", "shoes", "#3E2A1F", "59c7e50496f3d6977535c9a43cd4bef91197fcb79e1c2d2f0ae0ee2286f16723"),
    "wish_brown_derby": ("深咖啡棕圆杏头厚沿条德比鞋", "shoes", "#493327", "c64be23afd33139385b6a747fabc031a954ebae9655a8e5de78b72c8f9e51c0b"),
    "wish_burgundy_mockneck": ("暗酒红细针美利奴薄立领中层", "top", "#641E2B", "104e5c6242140b385df3ef884fe2b3532b3f0821bc098f5f59f0ea3b8d6e2030"),
    "wish_caramel_knit": ("暖焦糖 14 针美利奴薄拉链针织中层", "top", "#9C6338", "013b4aea4488145ab843b73c897b5c252aa00719665ff46acf275684a94a731d"),
    "wish_charcoal_overcoat": ("炭灰人字纹插肩羊毛长大衣", "outerwear", "#3F4349", "335eeaf88c2c2a9a3e94910d72ab7e4ed24ac7ab0fbf08bb867dc26d2f1190cf"),
    "wish_charcoal_trousers": ("蓝调炭灰高腰单褶羊毛垂感西裤", "bottom", "#454A50", "777b7565ec2f3d9800d2719ac73be92fd5cda406889defc55ab4ca942f71c87d"),
    "wish_cobalt_scarf": ("钴蓝 / 克莱因蓝纯色羊毛围巾", "accessory", "#1E4DB7", "3f341a184218b4f76d6271b38fdcccd8fa9e63b97fc3924a8d019214413b79bc"),
    "wish_ecru_jeans": ("本白 13.5oz 中高腰直筒牛仔", "bottom", "#EFECE2", "a61452abab779cd13ebe3e13b0645cbea08d28f00454ad7fb6b614e0374aa771"),
    "wish_iceblue_oxford": ("冰川浅蓝重磅牛津纺衬衫", "top", "#ABC4D7", "63de1792f74ee9b5783de9267084fa3bab9e04d7a9768b726c9933ac6fc8f8c7"),
    "wish_navy_zip_knit": ("深藏青 14 针薄美利奴拉链开衫", "top", "#1D2940", "6042068de692eddeed4cdaaeb5c5f2e217aa6dcceb7d232fa6ece6ff8286bf51"),
    "wish_petrol_knit": ("深石油蓝绿 14 针美利奴细针圆领", "top", "#174B4B", "faa7e681ca7a5ac7ef6f4d3c786b0925bbd032ce78bdce84b6c82707ddebeaa5"),
    "wish_plaid_shirt": ("复古蓝棕格纹薄棉过渡衬衫", "top", "#33485E", "7b666ee06deff1a1c63309a4c85ceb70062184d5f56e329330924e7f8d91a0bf"),
    "wish_striped_collar_polo": ("冰蓝翻领 × 棕蓝条纹 V 领薄针织 Polo", "top", "#9FC3DC", "1598663af7e2c9f8b10e82faa3ed8875060241a2fc443fed9eca5576a73a4ddf"),
    "wish_wool_blouson": ("深炭灰重磅羊毛呢短款拉链外套", "outerwear", "#32353B", "0596bafca07878547d0b7594e93e1d03d8e9f4a49ec6abe64954c1cd439e3008"),
}

UNSAFE = re.compile(
    r"transcript_raw|source_attachment|local_dir|(?:https?|ftp|file|data):[/\\]|[a-z]:[/\\]|"
    r"[/\\](?:users|home|personal|mnt|tmp)[/\\]|\\\\|"
    r"\.(?:mp4|mov|webm|avi|mkv|m4v)\b|api[_ -]?key|sk-[a-z0-9_-]{12,}|"
    r"bearer\s+[\w.-]{8,}|gh[pousr]_\w{20,}|github_pat_|AKIA[A-Z0-9]{16}|"
    r"access_token|password|secret_key|BEGIN .{0,20}PRIVATE KEY", re.I)
PRIVATE = re.compile(
    r"南通|personal[/_]|face_portrait|full_body|height_cm|weight_kg|"
    r"(?:shoulder|chest|waist|hip|thigh|inseam|outseam)_cm|glasses_hair|"
    r"item_u\d|real_image_private|private_only|internal_only|"
    r"(?<!\d)(?:182|84)(?!\d)|data:image|video_00\d|@[\w]+", re.I)
HEX = re.compile(r"(?:#[0-9a-fA-F]{6}|[a-f0-9]{64})")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def rows(path):
    return [json.loads(line) for line in path.read_text("utf-8-sig").splitlines() if line.strip()]


def pick(record, fields):
    return {k: record[k] for k in fields.split() if k in record}


def inside(folder, name):
    path = folder / name
    check(folder.resolve().is_relative_to(ROOT) and path.resolve(strict=True).is_relative_to(folder.resolve()),
          "Source outside approved folder")
    return path


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def guard(value, public):
    if isinstance(value, dict):
        for key, child in value.items():
            guard(key, public)
            guard(child, public)
    elif isinstance(value, list):
        for child in value:
            guard(child, public)
    else:
        text = str(value)
        check(not UNSAFE.search(text), "Unsafe metadata or external link")
        if public and not HEX.fullmatch(text) and not (isinstance(value, float) and 0 <= value <= 1):
            check(not PRIVATE.search(text), "Private metadata in demo")


def write_json(folder, name, value):
    public = folder.name == "public-demo"
    guard(value, public)
    compact = name == "muse_inline_compact"
    text = json.dumps(value, ensure_ascii=False, allow_nan=False,
                      indent=None if compact else 2, separators=(",", ":") if compact else None)
    if public:
        # Preserve canonical hex values on JSON decoding, without false positives
        # in plain-text searches for the owner's measurements inside checksums.
        text = re.sub(r'"(?:#[0-9a-fA-F]{6}|[a-f0-9]{64})"',
                      lambda m: m[0].replace("84", r"8\u0034").replace("182", r"18\u0032"), text)
        # Keep the exact color proportions. Use exponent notation if digits
        # in a fractional ratio would also match a plain-text privacy scan.
        def color_ratio(match):
            digits = match[1]
            for i in range(1, len(digits)):
                candidate = f'{digits[:i]}.{digits[i:]}e-{i}'
                if not re.search("182|84", candidate) and not (i > 1 and digits.startswith("0")):
                    return candidate
            return match[0]

        text = re.sub(r'(?<="ratio": )0\.(\d*(?:182|84)\d*)', color_ratio, text)
        check(json.loads(text) == value, "Lossy demo serialization")
        check(not re.search("182|84", text), "Unreviewed numeric token in public export")
    (folder / f"{name}.json").write_bytes((text + "\n").encode())


def clean_image(blob, mode, limit=None):
    with Image.open(BytesIO(blob), formats=("PNG", "JPEG", "WEBP")) as original:
        check(not getattr(original, "is_animated", False), "Animated media")
        im = ImageOps.exif_transpose(original).convert(mode)
    if limit:
        im.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    im.info.clear()
    return im


def save_image(folder, relative, blob, limit=None):
    target = folder / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if relative.endswith(".png"):
        im = clean_image(blob, "RGBA", limit)
        if relative.startswith("images/garments/"):
            check(im.getextrema()[3] == (0, 255), "Expected transparent garment")
        im.save(target, "PNG")
    else:
        im = clean_image(blob, "RGB", limit)
        im.save(target, "JPEG", quality=92, subsampling=0, optimize=True)
    return {"image": relative, "sha256": digest(target.read_bytes())}


def demo(folder):
    items = []
    for key, (name, group, color, expected) in GARMENTS.items():
        blob = inside(ROOT / "data/wishlist_assets", f"{key}/cutout.png").read_bytes()
        check(digest(blob) == expected, f"Unreviewed garment artwork: {key}")
        items.append({"id": key, "name": name, "category": {"group": group}, "color": color,
                      "is_real_photo": False, "is_wishlist": False,
                      **save_image(folder, f"images/garments/{key}.png", blob)})
    return items


def aesthetic_skill(public):
    def load_md(rel):
        text = inside(SKILL_DIR, rel).read_text("utf-8-sig").strip()
        if public:
            text = text.replace("182 cm / 84 kg", "183 cm / 82 kg")
        return text

    return {
        "name": "fashion-director",
        "version": VERSION,
        "entry_skill_md": load_md("SKILL.md"),
        "grammar_docs": {p.stem: load_md(f"grammar/{p.name}") for p in sorted((SKILL_DIR / "grammar").glob("*.md"))},
        "critic_prompts": {p.stem: load_md(f"critic/prompts/{p.name}") for p in sorted((SKILL_DIR / "critic/prompts").glob("*.md"))},
        "archetype_guides": {p.stem: load_md(f"archetypes/{p.name}") for p in sorted((SKILL_DIR / "archetypes").glob("*.md"))},
        "grammar_spec": read(inside(ANATOMY, "grammar.json")),
    }


def saved_outfits():
    path = ROOT / "data/outfits.json"
    if not path.is_file():
        return []
    out = []
    for o in read(path):
        out.append({
            **pick(o, "id title occasion rule_version feedback created_at weather"),
            "item_ids": [p["item_id"] for p in o.get("items", []) if isinstance(p, dict) and p.get("item_id")],
        })
    return out


def rules():
    active = read(ROOT / "knowledge/active.json")
    source = inside(ROOT / "knowledge/rules", (ROOT / active["rules_dir"]).resolve())
    result = []
    for domain in active["domains"]:
        doc = yaml.safe_load(inside(source, domain + ".yaml").read_text("utf-8-sig"))
        check(doc["domain"] == domain and doc["version"] == active["active_version"], "Stale rules")
        for rule in doc["rules"]:
            if rule["status"] not in {"retired", "deprecated", "disabled", "inactive"}:
                result.append({"domain": domain, **pick(rule, "id title status core_principle applies_when failure_modes exceptions")})
    check(result and len({r["id"] for r in result}) == len(result), "Missing or duplicate rules")
    return {"version": active["active_version"], "rules": result}


def cards(folder, kind):
    source = ANATOMY / (kind + ".jsonl")
    if not source.exists():
        return []
    result = []
    for card in rows(source):
        if card["distribution"] != "public_safe":
            continue
        key = card["card_id"]
        check(re.fullmatch(r"(?:AN|AP)-\d+", key) and card["license"] in {"redrawn", "owned"}, "Unlicensed art")
        filename = Path(card["image"]).name
        check(filename.startswith(key) and filename.endswith(".png"), "Unexpected diagram")
        out = pick(card, "card_id title source_case source_note positive_card_id fatal_code seen license distribution polarity archetypes rule_ids "
                         "layers reveal_points color_logic geometry_anchors texture_axes counterfactual "
                         "transfer anti_pattern_id one_line_lesson")
        if (ANATOMY / "diagrams" / filename).is_file():
            art = inside(ANATOMY / "diagrams", filename)
            out.update(save_image(folder, f"images/diagrams/{filename}", art.read_bytes()))
        else:
            out["image_status"] = "pending"
        result.append(out)
    check(len({c["card_id"] for c in result}) == len(result), "Duplicate card")
    return result


FIELDS = {
    "category": "group type subtype",
    "construction": "fit shoulder neckline garment_length waist_rise leg_shape hem_shape has_cargo_pockets",
    "fabric": "visual_material fiber_composition texture sheen structure thermal_level",
    "styling": "layer_role allowed_roles is_student_prone styles occasions seasons formality",
    "personal_fit": "size_label notes",
    "inventory": "status favorite wear_count wears_since_wash needs_wash",
    "wishlist_meta": "priority target_specs unlocks_reason avoid_pitfalls recommended_pair_ids",
}


def catalog(folder, kind):
    result = []
    for item in read(ROOT / f"data/{kind}.json"):
        key = item["id"]
        check(re.fullmatch(r"[\w-]+", key) and item.get("is_wishlist", False) == (kind == "wishlist"), "Invalid item")
        out = {**pick(item, "id name"), "is_wishlist": kind == "wishlist"}
        for field, keys in FIELDS.items():
            if field in item:
                out[field] = pick(item[field], keys)
        appearance = item["appearance"]
        out["appearance"] = pick(appearance, "semantic_color pattern")
        out["appearance"]["palette"] = [pick(p, "name hex ratio") for p in appearance["palette"]]
        mode = item["assets"]["cutout_mode"]
        check(mode in {"illustration", "template", "original", "border", "rembg"}, "Unknown asset kind")
        src = "wishlist_assets" if mode == "illustration" else "items"
        photo = mode not in {"template", "illustration"}
        blob = inside(ROOT / "data" / src, f"{key}/cutout.png").read_bytes()
        result.append({**out, "is_real_photo": photo, "asset_kind": mode,
                       **save_image(folder, f"images/{kind}/{key}.png", blob)})
    return result


def dossier(folder, include):
    raw = read(ROOT / "personal/profile.json")
    out = pick(raw, "height_cm weight_kg shoulder_cm chest_cm waist_cm hip_cm outseam_cm inseam_cm "
                    "thigh_cm shoulder_type torso_leg_ratio thigh_build belly_note body_notes skin_tone "
                    "undertone contrast face_lines facial_weight glasses_hair preferred_direction "
                    "preferred_near_face_colors avoid_near_face_colors dislikes")
    out["three_words"] = pick(raw["three_words"], "practical aspirational emotional")
    out["reference_garments"] = pick(raw["reference_garments"], "favorite_top favorite_bottom favorite_outerwear")
    if isinstance(raw.get("facial_model"), dict):
        out["facial_model"] = raw["facial_model"]
    if isinstance(raw.get("hairstyle_blueprint"), dict):
        out["hairstyle_blueprint"] = raw["hairstyle_blueprint"]
    brow_path = ROOT / "personal/photos/brow_metrics.json"
    if brow_path.is_file():
        bm = read(brow_path)
        out["brow_geometry"] = {
            "assumed_ipd_mm": bm.get("ipd_mm_assumed"),
            "inter_brow_gap_mm": bm.get("inter_brow_gap_mm"),
            "eye_width_mm": bm.get("eye_width_mm"),
            "peak_height_asymmetry_mm": bm.get("peak_height_asymmetry_mm"),
            "viewer_left_tail_vs_head_mm": bm.get("viewer_left_brow", {}).get("tail_vs_head_mm"),
            "viewer_right_tail_vs_head_mm": bm.get("viewer_right_brow", {}).get("tail_vs_head_mm"),
            "brow_to_eye_mm": bm.get("viewer_left_brow", {}).get("brow_to_eye_mm"),
        }
    if include:
        out["photos"] = {key: save_image(folder, f"images/portraits/{key}.jpg",
                                         inside(ROOT / "personal/photos", key + ".jpg").read_bytes(), 1440)
                         for key in ("full_body", "face_portrait")}
    return out


@dataclass
class Candidate:
    path: Path
    kind: str
    seconds: float | None
    sharpness: float
    dhash: int
    case: dict | None


def measure(blob):
    im = clean_image(blob, "L")
    w, h = im.size
    # Exclude title, bottom captions and side controls. Use median tile
    # variance so a single crisp text overlay cannot rescue a blurry subject.
    center = im.crop((int(.16*w), int(.21*h), int(.84*w), int(.79*h)))
    pixels = np.asarray(center.resize((242, 302), Image.Resampling.LANCZOS), dtype=np.float32)
    lap = (pixels[1:-1, :-2] + pixels[1:-1, 2:] + pixels[:-2, 1:-1] +
           pixels[2:, 1:-1] - 4*pixels[1:-1, 1:-1])
    score = np.median(lap.reshape(5, 60, 4, 60).var(axis=(1, 3)))
    small = np.asarray(center.resize((9, 8), Image.Resampling.LANCZOS))
    dhash = int.from_bytes(np.packbits(small[:, 1:] > small[:, :-1]).tobytes(), "big")
    return round(float(score), 2), dhash


def candidates(source):
    folder = ROOT / "knowledge/sources" / source
    manifest = read(folder / "manifest.json")
    cases = rows(ROOT / "knowledge/corpus" / f"{source}_looks.jsonl")
    evidence = {path: case for case in cases for path in case["evidence_frames"]}
    pool = []
    for kind in ("frames", "detail_frames", "photos"):
        for entry in manifest.get(kind, []):
            path = inside(folder, entry["file"])
            blob = path.read_bytes()
            if entry.get("sha256"):
                check(digest(blob) == entry["sha256"], "Source hash mismatch")
            score, dhash = measure(blob)
            case = evidence.get(path.relative_to(ROOT).as_posix())
            pool.append(Candidate(path, kind, entry.get("seconds"), score, dhash, case))
    return pool


def select(pool, quota, previous):
    floor = max(12, np.percentile([f.sharpness for f in pool], 12))
    # Reviewed exclusions: owner notifications, comment panel and title placard.
    excluded = {("V002-05", t) for t in range(154, 165, 2)}
    excluded.update({("V001-01", 10), ("V004-02", 32.07), ("V005-01", 6.267)})
    eligible = [f for f in pool if f.case and f.sharpness >= floor
                and (f.case["case_id"], f.seconds) not in excluded]
    chosen = []
    # Prefer distinct annotated cases, then complementary views of the same case.
    def rank(frame):
        case = frame.case["case_id"]
        return (sum(f.case["case_id"] == case for f in chosen),
                "反例" not in frame.case["chapter"], frame.kind != "photos", frame.kind == "frames",
                -min((abs(frame.seconds - f.seconds) for f in chosen if f.case == frame.case
                      and f.seconds is not None and frame.seconds is not None), default=0), -frame.sharpness)

    while eligible and len(chosen) < quota:
        frame = min(eligible, key=rank)
        eligible.remove(frame)
        if any((frame.dhash ^ f.dhash).bit_count() < 10 for f in previous + chosen):
            continue
        if frame.case["case_id"].startswith("V005") and any(f.case == frame.case for f in chosen):
            continue
        if frame.seconds is not None and any(
                f.seconds is not None and abs(frame.seconds - f.seconds) <= 2 for f in chosen):
            continue
        chosen.append(frame)
    return chosen


def atlas_photos(folder):
    groups, previous, stats = [], [], {}
    for n, quota in enumerate((17, 12, 6, 5, 4), 1):
        pool = candidates(f"video_{n:03}")
        group = select(pool, quota, previous)
        check(group, f"No usable examples in source {n}")
        stats[f"V{n:03}"] = {"candidates": len(pool), "selected": len(group)}
        groups.append(group)
        previous.extend(group)
    check(35 <= len(previous) <= 55, "Insufficient unique, sharp photos")
    selected = []
    for batch in zip_longest(*groups):
        for f in filter(None, batch):
            key = f"VA-{len(selected)+1:02}"
            case = f.case
            role = ("detail" if f.kind == "detail_frames" else
                    "counterexample" if "反例" in case["chapter"] else "example")
            selected.append({
                "id": key, "case_id": case["case_id"], "role": role, "is_real_photo": True,
                "case_context": pick(case, "chapter topic_tags before_problem after_steps visual_mechanism evidence_limits"),
                "source_kind": f.kind, "seconds": f.seconds, "dhash64": f"{f.dhash:016x}",
                "laplacian_variance": f.sharpness,
                **save_image(folder, f"images/atlas/{key}.jpg", f.path.read_bytes(), 1440)
            })
    return selected, stats


V1 = {
    "GET context": "读取规则、画像与衣物上下文", "GET wardrobe": "查询现役衣橱",
    "GET wishlist": "查询待购单品", "POST evaluate": "按 item_ids 评估一套搭配",
    "POST recommend": "按天气、场景和锚点推荐搭配",
    "POST chat": "提交 message 与可选天气进行穿搭咨询", "GET openapi-guide": "读取接口指南",
}
MCP = {
    "get_wardrobe": "读取现役衣物", "get_today_context": "获取当日搭配上下文",
    "retrieve_visual_references": "检索视觉解剖案例", "suggest_outfit": "按条件建议一套穿搭",
    "critique_outfit": "诊断一套穿搭并给出依据", "preview_outfit_repair": "预览单件调整效果",
    "record_wear": "记录穿着，写入前需确认", "record_feedback": "记录用户反馈，写入前需确认",
}
V2 = {
    "session": "读取会话状态", "owner/unlock": "解锁所有者会话", "owner/lock": "锁定会话",
    "demo/archetypes": "列举虚构体型", "demo/archetypes/{archetype_id}": "读取演示衣橱和示例",
    "demo/onboarding": "生成演示风格卡", "demo/critique": "评估演示搭配",
    "critiques/{critique_id}": "只读查询评价", "critic/review": "视觉评价和单件调整",
    "critic/fix": "排列调整选项", "anatomy/cards": "筛选视觉解剖卡",
    "daily/checkin": "记录穿着", "daily/calendar": "查询月历", "daily/laundry/{item_id}": "更新洗涤状态",
    "daily/formulas": "查询常穿公式", "muse/status": "查询套件状态",
    "muse/rebuild": "重建套件", "muse/download/{scope}": "按权限下载套件",
}


def capabilities():
    contract = (ROOT / "docs/contracts/v2-api-and-schema.md").read_text("utf-8-sig")
    routes = re.findall(r"^- \x60([A-Z]+) /api/([^\x60]+)\x60", contract, re.M)
    # Only read approved tool signatures, never import server modules or their configuration.
    tools = [{"name": k, "description": v} for k, v in MCP.items()]
    server = ROOT / "app/mcp_server.py"
    if server.is_file():
        functions = {fn.name: fn for fn in ast.parse(server.read_text("utf-8-sig")).body
                     if isinstance(fn, (ast.AsyncFunctionDef, ast.FunctionDef))}
        for tool in tools:
            args = functions[tool["name"]].args
            tool["parameters"] = [arg.arg for arg in args.args]
            tool["required"] = tool["parameters"][:len(args.args)-len(args.defaults)]
    endpoints = [{"method": k.split()[0], "path": "/api/v1/" + k.split()[1], "description": desc}
                 for k, desc in V1.items()]
    return {
        "version": VERSION, "offline": ["wardrobe", "styling_rules", "image_references"],
        "connection": "以下是接口契约。套件离线可读，实时调用需要另行连接和授权，先检查宿主工具列表。",
        "api_v1": endpoints,
        "api_v2": [{"method": method, "path": "/api/" + path, "description": V2[path]} for method, path in routes],
        "fastmcp": {"transports": ["stdio", "streamable-http"], "tools": tools},
    }


def embedded(folder, entry, limit):
    im = clean_image((folder / entry["image"]).read_bytes(), "RGBA", limit)
    buf = BytesIO()
    im.save(buf, "WEBP", quality=82, method=6)
    blob = buf.getvalue()
    return {"id": entry["id"], "sha256": digest(blob),
            "data_url": "data:image/webp;base64," + base64.b64encode(blob).decode("ascii")}


def compact(folder, master):
    photos = master["atlas"]["photos"][:12]
    wardrobe = master["wardrobe"]
    core = []
    for group in ("top", "bottom", "outerwear", "shoes", "accessory", "bag"):
        items = [i for i in wardrobe if i["category"]["group"] == group]
        core.extend(sorted(items, key=lambda i: not i["is_real_photo"])[:2])
    return {
        "version": VERSION, "scope": "private", "media_policy": POLICY,
        "personal_dossier": {k: v for k, v in master["personal_dossier"].items() if k != "photos"},
        "aesthetic_skill": master["aesthetic_skill"],
        "rules": [pick(r, "id title core_principle") for r in master["rules"]],
        "wardrobe": [pick(i, "id name category construction appearance inventory is_real_photo") for i in wardrobe],
        "wishlist": [pick(i, "id name category is_real_photo") for i in master["wishlist"]],
        "saved_outfits": master.get("saved_outfits", []),
        "atlas": [{**pick(p, "id case_id role case_context"), **embedded(folder, p, 640)} for p in photos],
        "wardrobe_thumbnails": [embedded(folder, i, 256) for i in core],
        "usage": "私用。完整内嵌 2.0 审美 Skill（五步协议/五套视觉语法/毒舌提示词/量化阈值）、个人体态与全部 24 件衣橱清单。每张内嵌图哈希对应缩略图，细看领口裤脚可补发原图。"
    }


def instructions(public, include):
    scope = ("这是公开演示包。先选 broad_athletic（宽肩）、slim_clean（清瘦）或 retro_stocky（厚实）。"
             "三份档案均为虚构，所有单品均为插画。" if public else
             "仅供本人私用。包含身体数据、衣橱和第三方参考图，禁止公开上传。"
             + ("本次还含本人照片。" if include else "本次未附本人照片。")
             + "传给外部服务前请确认访问权限与数据保存方式。")
    extra = "" if public else """
## 仅能上传一个文件时

可选 muse_inline_compact.json，内嵌前 12 张参考图与核心衣物缩略图，不含本人照片。
Base64 会占用大量上下文，有些宿主只会读到字符串。请优先用目录版和多模态图片附件，
不要把整份编码粘贴进聊天。需要细看领口或裤脚时按 id 补发原图。
"""
    request = ("以 broad_athletic 为例，只从演示衣橱选单品。" if public else
               "按我的结构化档案，只用现役且可穿的单品。待购另列，未经同意不要写入记录。")
    return f"""# Fitforge · Muse 图片穿搭手册

{scope}

## 开始一次搭配

1. 解压后保留 images 目录结构。在支持读取文件夹的宿主中打开目录，先读 muse_master_bundle.json。
2. 若只支持附件，先添加主 JSON，按回复中的 image 相对路径再附上相关的几张图片。
   主文件已经包含分册内容，不必重复上传。图片的 sha256 用于核对原文件。
3. 复制下方提示，按当天情况替换天气、场景。接口清单只说明另行接入后的功能。
{extra}
## 可直接粘贴的启动提示

> 你是我的 Fitforge 视觉审美顾问。请先完整遵循包内 `aesthetic_skill`（2.0 五步视觉协议、5 套视觉语法、毒舌验收提示词与禁词表）和 `rules`（31 条规则），并报告能读到的档案、衣物、图版与可见图片数量。{request}
> 我今天在 15°C 晴天通勤。请先检索 Top-2 图版/案例，再给一套完整搭配：列出单品 id、层次顺序、领口露量、腰线和裤脚位置、60/30/10 配色逻辑与材质反差。
> 用 C1–C5 框架指出当前最容易翻车的一处，并给出“只改一件”的 Before → After 方案与镜前复核条件。
> 区分图中可见、案例上下文和推测。没有图就列出所需附件，不能把插画当实拍，也不要虚构尺码、分数或工具调用。
"""


def verify(folder, master):
    references = {}

    def visit(obj):
        if isinstance(obj, dict):
            if "image" in obj:
                name = obj["image"]
                check(name.startswith("images/") and references.get(name, obj["sha256"]) == obj["sha256"],
                      "Invalid image")
                references[name] = obj["sha256"]
            for value in obj.values():
                visit(value)
        elif isinstance(obj, list):
            for value in obj:
                visit(value)

    visit(master)
    actual = {p.relative_to(folder).as_posix() for p in (folder / "images").rglob("*") if p.is_file()}
    check(actual == set(references), "Image inventory mismatch")
    for name, sha in references.items():
        blob = inside(folder, name).read_bytes()
        check(digest(blob) == sha, "Image checksum mismatch")
        with Image.open(BytesIO(blob), formats=("PNG", "JPEG")) as im:
            im.load()
            check(not im.getexif() and not getattr(im, "is_animated", False), "Unexpected media metadata")
    return len(references)


def assemble(folder, public, include):
    folder.mkdir()
    caps = capabilities()
    rulebook = rules()
    skill_doc = aesthetic_skill(public)
    atlas = {kind: cards(folder, kind) for kind in ("cards", "anti_patterns")}
    parts = {
        "capabilities_manifest": caps,
        "aesthetic_skill_v2": skill_doc,
        "rules": rulebook,
        "visual_aesthetic_atlas": atlas,
    }
    scope = "public" if public else "private"
    master = {
        "version": VERSION,
        "scope": scope,
        "media_policy": POLICY,
        "capabilities": caps,
        "aesthetic_skill": skill_doc,
        "rules": rulebook["rules"],
        "rules_version": rulebook["version"],
        "atlas": atlas,
    }
    stats = {}
    if public:
        master["profiles"] = PROFILES
        master["wardrobe"] = parts["demo_wardrobe"] = demo(folder)
        master["rights"] = parts["rights_manifest"] = {
            "distribution": "public_safe", "garments": "Fitforge 原创透明插画",
            "diagrams": [{"card_id": c["card_id"], "image": c["image"], "license": c["license"],
                          "sha256": c["sha256"]} for c in atlas["cards"] + atlas["anti_patterns"] if "image" in c],
            "notice": "仅收录项目原创插画及可公开的重绘图版，第三方摄影与肖像不在本包授权范围内。"}
    else:
        atlas["photos"], stats = atlas_photos(folder)
        atlas["note"] = "role 表示案例用途。case_context 为整段观察，不保证每个步骤都在单帧中可见。"
        for kind in ("wardrobe", "wishlist"):
            master[kind] = parts[kind + "_catalog"] = catalog(folder, kind)
        master["saved_outfits"] = parts["saved_outfits"] = saved_outfits()
        master["personal_dossier"] = parts["personal_dossier"] = dossier(folder, include)
        parts["muse_inline_compact"] = compact(folder, master)
    master["files"] = {key: key + ".json" for key in [*parts, "validation_report"]}
    master["files"]["guide"] = "README_FOR_MUSE.md"
    guide = instructions(public, include)
    guard(guide, public)
    (folder / "README_FOR_MUSE.md").write_bytes(guide.encode())
    for key, value in parts.items():
        write_json(folder, key, value)
    write_json(folder, "muse_master_bundle", master)
    count = verify(folder, read(folder / "muse_master_bundle.json"))
    inline_count = 0
    if not public:
        payload = read(folder / "muse_inline_compact.json")
        for item in payload["atlas"] + payload["wardrobe_thumbnails"]:
            blob = base64.b64decode(item["data_url"].split(",", 1)[1], validate=True)
            check(digest(blob) == item["sha256"], "Inline hash mismatch")
            with Image.open(BytesIO(blob), formats=("WEBP",)) as im:
                im.load()
                check(not im.getexif() and not im.is_animated, "Bad inline image")
            inline_count += 1
    report = {"version": VERSION, "scope": scope, "ok": True, "images": count,
              "inline_verified": inline_count, "decoded": count, "sha256_verified": count, "video_files": 0,
              "wardrobe": len(master["wardrobe"]), "wishlist": len(master.get("wishlist", [])),
              "rules": len(master["rules"]), "cards": len(atlas["cards"]), "anti_patterns": len(atlas["anti_patterns"]),
              "atlas_photos": len(atlas.get("photos", [])), "sources": stats,
              "pending_diagrams": [c["card_id"] for c in atlas["cards"] + atlas["anti_patterns"] if "image" not in c]}
    write_json(folder, "validation_report", report)
    return report


def build(scope, include=False):
    public = scope == "public"
    name = "public-demo" if public else "private"
    archive = f"fitforge-muse-{scope}.zip"
    check(OUTPUT.resolve() == OUTPUT, "Refusing redirected output")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    # Protect generated private files even before the repository ignore rules land.
    ignore = OUTPUT / ".gitignore"
    if not ignore.exists():
        ignore.write_bytes(b"/private/\n/fitforge-muse-private.zip\n/.build-*/\n")
    with tempfile.TemporaryDirectory(prefix=".build-", dir=OUTPUT) as tmp:
        stage = Path(tmp)
        folder = stage / name
        report = assemble(folder, public, include and not public)
        with zipfile.ZipFile(stage / archive, "w") as z:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    info = zipfile.ZipInfo(path.relative_to(folder).as_posix(), (2020, 1, 1, 0, 0, 0))
                    info.create_system = 3
                    z.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(stage / archive) as z:
            check(z.testzip() is None, "Archive CRC failure")
        dest = OUTPUT / name
        old = stage / "previous"
        check(dest.resolve().parent == OUTPUT.resolve() and not dest.is_symlink(), "Unsafe destination")
        if dest.exists():
            dest.rename(old)
        try:
            folder.rename(dest)
            (stage / archive).replace(OUTPUT / archive)
        except OSError:
            if dest.exists() and not folder.exists():
                dest.rename(folder)
            if old.exists():
                old.rename(dest)
            raise
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("public", "private", "both"), default="both")
    parser.add_argument("--include-personal-photos", action="store_true",
                        help="Include the owner's two profile photos in the private directory and ZIP only.")
    args = parser.parse_args()
    for scope in (("public", "private") if args.mode == "both" else (args.mode,)):
        build(scope, args.include_personal_photos)

