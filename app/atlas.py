"""Versioned anatomy atlas. Public consumers never receive private source paths."""

import io
import json
import re
from functools import lru_cache

from PIL import Image, ImageColor, ImageDraw

from rule_engine import PROJECT_ROOT, UPPER, _layer_role, _primary_color, _resolve_roles

ROOT = PROJECT_ROOT / "knowledge/anatomy/v2.0.0"
TYPES = ("broad_athletic", "slim_clean", "retro_stocky")
_SEEDS = [
    (
        "藏青短夹克 × 冰蓝翻领 × 本白直筒",
        "positive",
        "outerwear top bottom",
        "1C2638 A8CBE0 EFECE2",
        "翻领外翻 3 cm，前摆全扎至腰带上沿。",
        "L04 L05 T01 V01",
    ),
    (
        "燕麦开衫 × 白衬衫 × 石灰裤",
        "positive",
        "mid_layer top bottom",
        "A89B86 F5F3ED 737574",
        "开衫只扣腰上第二颗，衬衫袖口露 1 cm。",
        "L05 T06 V03",
    ),
    (
        "烟草棕工装 × 奶油针织 × 深靛直筒",
        "positive",
        "outerwear top bottom",
        "855238 E7D9BB 273248",
        "前襟敞开留两条直线，深靛裤脚落在鞋面上沿。",
        "V01 V05 L05",
    ),
    (
        "深浅领边的三角留白",
        "detail",
        "outerwear mid_layer top bottom",
        "252733 434550 F4F4ED A9A59F",
        "拉链停在胸骨上缘，让浅色内领露出 1.5 cm。",
        "T02 T09 L05",
    ),
    (
        "长下摆覆盖低裤腰",
        "counterexample",
        "top bottom",
        "786858 524941",
        "长下摆压低转折点，前摆收进裤腰，露出一指腰头。",
        "L04 V01",
    ),
    (
        "粗针织与光面鞋的间隔",
        "detail",
        "top bottom shoes",
        "B6A38D 514945 271D1A",
        "粗针织与皮鞋之间留一段哑光直筒，裤脚不堆褶。",
        "V03 V05",
    ),
]


def _fallback():
    result = []
    for n, (title, polarity, roles, hexes, lesson, rules) in enumerate(_SEEDS):
        cid = f"FF-{n + 1:02}"
        colors = ["#" + h for h in hexes.split()]
        layers = [
            {"role": r, "desc": d}
            for r, d in zip(
                roles.split(), title.split(" × ") if " × " in title else [title] * 4
            )
        ]
        result.append(
            {
                "card_id": cid,
                "title": title,
                "polarity": polarity,
                "license": "redrawn",
                "distribution": "public_safe",
                "archetypes": [TYPES[n]] if n < 3 else list(TYPES),
                "image": f"diagrams/{cid}.png",
                "layers": layers,
                "rule_ids": rules.split(),
                "one_line_lesson": lesson,
                "reveal_points": [
                    {"point": "collar" if n in (0, 3) else "hem", "desc": lesson}
                ],
                "geometry_anchors": {
                    "A1_shoulder": "肩线对准肩峰",
                    "A2_waist": "露腰头",
                    "A3_trouser": "直筒",
                    "A4_shoe_hem": "轻触鞋面",
                },
                "color_logic": {
                    **{
                        k: [{"hex": c}]
                        for k, c in zip(
                            ("base", "bridge", "accent", "bottom_light"), colors
                        )
                    },
                    "face_contrast": ("high", "medium", "low")[n % 3],
                },
                "transfer": {
                    TYPES[0]: "敞开正肩外层",
                    TYPES[1]: "微落肩增加横向支撑",
                    TYPES[2]: "保留纵向门襟",
                },
            }
        )
    return result


@lru_cache(maxsize=4)
def _load(root, stamps):
    def read(name, default):
        try:
            raw = (root / name).read_text("utf-8-sig")
            if name.endswith("jsonl"):
                return [
                    row
                    for line in raw.splitlines()
                    if line.strip() and isinstance(row := json.loads(line), dict)
                ]
            return json.loads(raw)
        except (OSError, ValueError):
            return default

    cards = [
        c
        for c in read("cards.jsonl", [])
        if c.get("card_id") and c.get("title") and c.get("image")
    ]
    return (
        cards or _fallback(),
        read("anti_patterns.jsonl", []),
        read("grammar.json", {}),
    )


def load_atlas():
    files = [
        ROOT / name for name in ("cards.jsonl", "anti_patterns.jsonl", "grammar.json")
    ]
    return _load(ROOT, tuple(p.stat().st_mtime_ns if p.is_file() else 0 for p in files))


def cards(public_only=False):
    result = []
    positives, negatives, _ = load_atlas()
    for c in [*positives, *negatives]:
        if not c.get("card_id") or not c.get("image") or not c.get("title"):
            continue
        if public_only and (
            c.get("license") not in ("redrawn", "owned")
            or c.get("distribution") != "public_safe"
        ):
            continue
        image = str(c["image"])
        if not re.fullmatch(
            r"(?:(?:images|diagrams)/|/anatomy-media/)?[\w.-]+\.(?:png|jpg|jpeg|webp)",
            image,
        ):
            continue
        row = dict(c, image="/anatomy-media/" + image.split("/")[-1])
        if public_only:
            row = {
                k: v
                for k, v in row.items()
                if k
                in {
                    "card_id",
                    "title",
                    "license",
                    "distribution",
                    "image",
                    "polarity",
                    "archetypes",
                    "rule_ids",
                    "layers",
                    "reveal_points",
                    "color_logic",
                    "geometry_anchors",
                    "texture_axes",
                    "counterfactual",
                    "transfer",
                    "anti_pattern_id",
                    "one_line_lesson",
                }
            }
        result.append(row)
    return result


def diagram(filename, public_only=True):
    card = next(
        (c for c in cards(public_only) if c["image"] == "/anatomy-media/" + filename),
        None,
    )
    if not card:
        return None
    for folder in ("diagrams", "images"):
        path = ROOT / folder / filename
        if path.is_file() and path.resolve().parent == (ROOT / folder).resolve():
            return path.read_bytes()
    # In-memory vector study for a missing illustration, drawn from the card palette.
    colors = _colors(card)
    a, b, c, d = (colors + ["#242F3A", "#DAD4BE", "#FAFAF0", "#54473B"])[:4]
    im = Image.new("RGB", (480, 640), "#F4F1EA")
    draw = ImageDraw.Draw(im)
    draw.polygon(
        [
            (159, 277),
            (321, 277),
            (336, 564),
            (255, 564),
            (239, 368),
            (224, 564),
            (144, 564),
        ],
        fill=d if len(colors) > 3 else c,
    )
    draw.polygon([(184, 80), (296, 80), (312, 277), (168, 277)], fill=b)
    draw.polygon(
        [(194, 80), (286, 80), (240, 150)], fill=c if len(colors) > 3 else "#FCFBF5"
    )
    hem = 340 if card.get("polarity") == "counterexample" else 265
    for side in (-1, 1):
        draw.polygon(
            [
                (240 + side * x, y)
                for x, y in [
                    (44, 70),
                    (117, 96),
                    (172, 295),
                    (126, 311),
                    (91, 169),
                    (94, hem),
                    (23, hem),
                    (28, 143),
                ]
            ],
            fill=a,
        )
        draw.polygon(
            [
                (240 + side * x, y)
                for x, y in [(17, 570), (92, 570), (121, 594), (14, 594)]
            ],
            fill=a,
        )
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _colors(card):
    logic = card.get("color_logic") or {}
    return [
        s["hex"]
        for k in ("base", "bridge", "accent", "bottom_light")
        for s in logic.get(k, []) or []
        if isinstance(s, dict) and re.fullmatch("#[0-9a-fA-F]{6}", str(s.get("hex")))
    ]


def _contrast(colors):
    levels = [
        sum(v * w for v, w in zip(ImageColor.getrgb(h), (0.21, 0.72, 0.07)))
        for h in colors
    ]
    return max(levels) - min(levels) if levels else 0


def retrieve_references(items, profile, archetype_id, public_only=False, top_k=2):
    profile = profile or {}
    items = _resolve_roles(items)
    roles = {_layer_role(i) for i in items}
    count = len(roles.intersection(UPPER))
    contrast = _contrast([_primary_color(i).get("hex", "#888888") for i in items])
    cues = {
        "cropped": "短",
        "structured": "正肩",
        "dropped": "落肩",
        "straight": "直筒",
        "wide_leg": "宽",
        "high": "高腰",
    }
    shape = {
        cues[v]
        for i in items
        for k, v in i.get("construction", {}).items()
        if k in ("shoulder", "leg_shape", "garment_length", "waist_rise") and v in cues
    }
    ranked = []
    for card in cards(public_only):
        cr = {l.get("role") for l in card.get("layers", [])}
        overlap = roles & cr
        layers = len(cr.intersection(UPPER))
        text = (
            card["title"]
            + str(card.get("geometry_anchors", ""))
            + str(card.get("layers", ""))
        )
        aligned = sorted(s for s in shape if s in text)
        applies = archetype_id in card.get("archetypes", [])
        distance = abs(contrast - _contrast(_colors(card)))
        face = card.get("color_logic", {}).get("face_contrast") == profile.get(
            "contrast", "medium"
        )
        score = (
            30 / (1 + abs(count - layers))
            + 20 * len(overlap) / max(1, len(roles | cr))
            + 20 * len(aligned) / max(1, len(shape))
            + 15 * (1 - distance / 255)
            + 5 * face
            + 10 * applies
        )
        match = [
            f"上身{count}层" if count == layers else f"对照{layers}层结构",
            *aligned,
        ]
        if distance < 45:
            match.append("明暗跨度接近")
        if applies:
            match.append(card.get("transfer", {}).get(archetype_id) or "原型适配")
        lesson = card.get("one_line_lesson") or next(
            (r.get("desc") for r in card.get("reveal_points", []) if r.get("desc")),
            card["title"],
        )
        note = f"当前上身{count}层，参考{layers}层。{lesson}"
        ref = {
            k: card.get(k)
            for k in ("card_id", "title", "license", "image", "polarity", "rule_ids")
        }
        ranked.append((score, dict(ref, matched_on=match, comparison_note=note)))
    ranked.sort(key=lambda r: -r[0])
    chosen = []
    while ranked and len(chosen) < top_k:
        preferred = ("positive",) if not chosen else ("detail", "counterexample")
        index = next(
            (n for n, (_, r) in enumerate(ranked) if r["polarity"] in preferred), 0
        )
        chosen.append(ranked.pop(index)[1])
    return chosen
