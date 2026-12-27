"""Shared, deterministic rubric for flat lays, demo looks and repair candidates."""

from itertools import pairwise
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

import atlas
import rule_engine as rules
from collage_renderer import metadata_ratios, swatch

DIMS = {
    "silhouette": ("轮廓几何", 25),
    "color": ("色彩逻辑", 25),
    "layering": ("层次露出", 20),
    "texture": ("材质反差", 15),
    "context": ("体态气象", 15),
}
BANNED = (
    "整体不错",
    "还可以",
    "很有质感",
    "提升气质",
    "简约大方",
    "百搭",
    "显胖",
    "腿短",
    "壮熊",
    "显瘦",
    "显矮",
    "身材差",
)
ISSUES = {
    "C1": (
        "neckline",
        "领口打架",
        ["L05", "T01", "T09"],
        "把外领打开至胸骨上缘，内领露出 1.5 cm。",
    ),
    "C2": ("waist", "腰线失踪", ["L04"], "把内搭前摆收入裤腰，露出一指腰头。"),
    "C3": (
        "palette",
        "色温撕裂",
        ["T04", "T09"],
        "缩小冷暖色中面积较小的一块，隔一层浅灰。",
    ),
    "C4": ("trouser", "头重脚轻", ["V01", "V05"], "换直落裤管，让裤口轻搭鞋面。"),
    "C5": (
        "footwear",
        "场合与鞋履不符",
        ["S01", "W02"],
        "按场合换鞋，检查鞋面材质与鞋底抓地力。",
    ),
}


def clean(text, fallback):
    extra = atlas.load_atlas()[2].get("visual_critic", {}).get("banned_words", [])
    if (
        not isinstance(text, str)
        or not text.strip()
        or any(w in text for w in (*BANNED, *extra))
    ):
        return fallback
    return text.strip()


def grade(result):
    overall = round(
        sum(result["dims"][key]["score"] * weight for key, (_, weight) in DIMS.items())
        / 100
    )
    result.update(
        overall=overall, grade="SABCD"[sum(overall < t for t in (90, 80, 70, 60))]
    )
    return result


def archetype(profile):
    if profile.get("archetype_id") in atlas.TYPES:
        return profile["archetype_id"]
    if profile.get("shoulder_type") == "broad":
        return atlas.TYPES[0]
    if profile.get("belly_note") == "slight" or profile.get("build") == "o_stocky":
        return atlas.TYPES[2]
    return atlas.TYPES[1]


def _light(item):
    color = rules._primary_color(item)
    return (color.get("lab") or swatch(color.get("hex", "#888888"))["lab"])[0]


def evaluate(
    items, profile, weather=None, occasion="daily", measurement=None, public=False
):
    measurement = measurement or {}
    items = rules._resolve_roles(items)
    slots = {rules._layer_role(i): i for i in items}
    layers = [slots[k] for k in (*rules.UPPER, "one_piece") if k in slots]
    upper = layers[-1] if layers else {}
    bottom, shoe = slots.get("bottom", {}), slots.get("shoes", {})
    cut = upper.get("construction", {})
    pants = bottom.get("construction", {})
    boxes = measurement.get("boxes", {})
    colors = measurement.get("color_ratio") or metadata_ratios(items)
    aid = archetype(profile)
    refs = atlas.retrieve_references(items, profile, aid, public_only=public)
    climate = rules.classify_weather_tier(weather)
    fatal = []
    actions = []
    anchors = {
        "A1": "pass" if upper else "unknown",
        "A2": "pass" if upper and bottom else "unknown",
        "A3": "pass" if bottom else "unknown",
        "A4": "pass" if shoe and bottom else "unknown",
    }

    def flag(code, item, seen, why):
        region, _, ids, action = ISSUES[code]
        x, y, w, h = boxes.get(item.get("id"), [0.15, 0.12, 0.7, 0.75])
        if code == "C1":
            x, w, h = x + 0.25 * w, 0.50 * w, 0.28 * h
        elif code == "C2":
            h *= 0.24
        fatal.append(
            {
                "code": code,
                "severity": 2,
                "bbox": [round(v, 5) for v in (x, y, w, h)],
                "region": region,
                "seen": seen,
                "why": why,
                "rule_ids": ids,
            }
        )
        actions.append(action)

    necks = {"high", "stand", "mockneck", "turtleneck", "mock_neck", "high_neck"}
    geometry = measurement.get("geometry", {})

    def light(item):
        # Legacy "original" assets can include a rectangular studio backdrop.
        if item.get("assets", {}).get("cutout_mode") == "original":
            return _light(item)
        return geometry.get(item["id"], {}).get("upper_lightness", _light(item))

    # An exposed light base can separate two dark outer frames.
    nearest = layers[:2]
    gap = abs(light(nearest[0]) - light(nearest[1])) if len(nearest) == 2 else 100
    stacked = any(
        all(i.get("construction", {}).get("neckline") in necks for i in pair)
        for pair in pairwise(layers)
    )
    minimum = atlas.load_atlas()[2].get("color_logic", {}).get("min_delta_l", 15)
    dark = gap < minimum and max(map(light, nearest), default=100) < 43
    if stacked or dark:
        flag(
            "C1",
            layers[0],
            "两道高领相叠" if stacked else f"相邻深色领边明度差仅 {gap:.1f} L*",
            "两层领边缺少可以辨认的转折，视线停在门襟下方。",
        )
    long = cut.get("garment_length") in ("long", "longline", "hip_length", "over_hip")
    low = pants.get("waist_rise") == "low"
    if (
        bottom
        and upper
        and (low or (long and cut.get("hem_shape") not in ("ribbed", "cinched")))
    ):
        anchors["A2"] = "warn"
        flag(
            "C2",
            bottom,
            "低腰裤头" if low else "外层衣长越过腰位",
            "上衣与裤腰的转折下移，裤线起点被遮挡。",
        )
    if colors["temp"] == "split":
        flag(
            "C3",
            upper,
            "冷暖两组彩色都占据较大面积",
            "冷暖主色同时抢焦点，缺少小面积呼应。",
        )
    taper = geometry.get(bottom.get("id"), {}).get("hem_to_knee")
    # Only use a measured narrowing as corroboration on tapered trousers.
    measured_taper = (
        taper is not None and taper < 0.72 and pants.get("leg_shape") == "tapered"
    )
    narrow = (
        measured_taper
        or pants.get("leg_shape") in ("skinny", "slim")
        or fit(bottom) < 0
    )
    if (
        bottom
        and upper
        and narrow
        and (fit(upper) > 0 or aid == "broad_athletic" or len(layers) > 1)
    ):
        anchors["A3"] = "warn"
        flag("C4", bottom, "上层外扩，裤管在膝下骤收", "肩部轮廓缺少下方的直线承托。")
    broad = (
        aid == "broad_athletic" and cut.get("shoulder") == "dropped" and fit(upper) > 0
    )
    if broad:
        anchors["A1"] = "warn"
    formal = occasion.lower() in (
        "business",
        "formal",
        "wedding",
        "interview",
        "商务",
        "正式",
        "婚礼",
        "面试",
    )
    form = shoe.get("styling", {}).get("formality", 0.4) or 0
    mismatch = (upper.get("styling", {}).get("formality") or 0.4) - form >= 0.45
    wet = bool(
        (weather or {}).get("is_rainy")
        and shoe
        and rules._is_suede_or_light_cotton(shoe)
    )
    if shoe and (wet or mismatch or (formal and form < 0.6)):
        anchors["A4"] = "warn"
        flag(
            "C5",
            shoe,
            "雨天配怕水鞋面" if wet else f"鞋履正式度 {form:.2f} 偏低",
            "鞋面容易留水痕。" if wet else "鞋型与上装或场合要求的正式度脱节。",
        )
    incomplete = not (shoe and (("top" in slots and bottom) or "one_piece" in slots))
    cramped = any(fit(a) > fit(b) for a, b in pairwise(layers))
    textures = {
        (i.get("fabric", {}).get("texture"), i.get("fabric", {}).get("sheen"))
        for i in items
    }
    tex_count = len(textures - {(None, None)})
    visible = measurement.get("visible", {})
    hidden = any(v < 1 for v in visible.values()) or any(
        s["exposure"] < 0.25 for s in geometry.values()
    )
    shoulder_note = (
        "肩线外扩，检查肩缝落点。" if broad else "肩线与腰头分界需在镜前复核。"
    )
    if taper is not None:
        shoulder_note += f"平铺裤脚宽度约为膝部的 {taper:.0%}。"
    elif bottom:
        shoulder_note += "裤口轻搭鞋面，保留完整裤线。"
    texture_note = f"记录到 {tex_count} 组纹理与光泽组合。"
    if len(layers) > 1:
        texture_note += "检查内外层明暗交界，避免反光面叠在同一处。"
    layer_note = f"上身 {len(layers)} 层。"
    if len(nearest) == 2:
        layer_note += f"贴身层与相邻层上缘明度差约 {gap:.1f} L*。"
    if hidden:
        layer_note += "拼图中有单品被大面积遮挡，需展开复核。"
    if cramped:
        layer_note += "内宽外窄，检查腋下余量。"
    thermal = 0
    context = "未提供体感温度，出门前复核外层厚度。"
    if climate:
        heat = rules._layer_heat(layers[::-1])
        lo, hi = rules._thermal_range(climate["temp_c"])
        thermal = min(36, 12 * max(0, lo - heat, heat - hi))
        context = f"体感 {climate['temp_c']:g}°C，上身保暖估值 {heat}，目标 {lo}–{hi}。"
    faults = {f["code"]: f for f in fatal}
    deviation = sum(
        abs(sum(s["ratio"] for s in colors[k]) - target)
        for k, target in (("base", 0.6), ("bridge", 0.3), ("accent", 0.1))
    )
    scores = {
        "silhouette": (
            96
            - 22 * ("C2" in faults)
            - 26 * ("C4" in faults)
            - 10 * broad
            - 22 * incomplete,
            shoulder_note,
        ),
        "color": (
            96 - round(deviation * 10) - 28 * ("C3" in faults) - 14 * dark,
            f"主色占 {sum(s['ratio'] for s in colors['base']):.0%}，对照 60/30/10 分配。",
        ),
        "layering": (
            94
            - 34 * ("C1" in faults)
            - 18 * cramped
            - 12 * hidden
            - 14 * (len(slots) != len(items)),
            layer_note,
        ),
        "texture": (
            68 + min(27, 9 * tex_count),
            texture_note,
        ),
        "context": (
            95 - thermal - 35 * ("C5" in faults) - 18 * incomplete - 6 * (not climate),
            context,
        ),
    }
    if incomplete:
        scores["silhouette"] = (
            scores["silhouette"][0],
            "缺少完整上装、下装或鞋履，轮廓判断有限。",
        )
    dims = {
        k: {"label": DIMS[k][0], "score": max(0, v), "note": note}
        for k, (v, note) in scores.items()
    }
    for code, key in zip(
        ISSUES, ("layering", "silhouette", "color", "silhouette", "context")
    ):
        if code in faults:
            dims[key]["note"] = faults[code]["seen"] + "。" + faults[code]["why"]
    headline = (
        ISSUES[fatal[0]["code"]][1] + "，" + actions[0]
        if fatal
        else dims["silhouette"]["note"] + dims["color"]["note"]
    )
    if "outerwear" in slots:
        actions.append("室内敞开外套，沿门襟保留一段纵向内层。")
    if bottom:
        actions.append("裤脚轻贴鞋面，走三步检查堆褶。")
    for ref in refs:
        ref["matched_on"] = [clean(v, "检查对应层位") for v in ref["matched_on"]]
        ref["comparison_note"] = clean(
            ref["comparison_note"], "比较领口露量与裤腰转折。"
        )
    if refs and fatal:
        refs[0]["comparison_note"] += " 本套" + fatal[0]["seen"] + "。"
    rendered = bool(boxes)
    result = {
        "version": "2.0.0",
        "archetype_id": aid,
        "mode": "offline",
        "dims": dims,
        "headline": headline,
        "anchors": anchors,
        "fatal": fatal,
        "color_ratio": colors,
        "references": refs,
        "wear_actions": actions or ["镜前复核领边与下摆。"],
        "item_ids": [i["id"] for i in items],
        "items": items,
        "placements": measurement.get("placements") or rules.auto_place_items(items),
        "evidence_level": "flatlay" if rendered or public else "metadata_only",
        "asset_quality": "demo_illustrations"
        if public
        else "real_photos"
        if len(boxes) == len(items)
        and all(
            i.get("assets", {}).get("cutout", "").startswith("/media/")
            and i.get("assets", {}).get("cutout_mode")
            not in ("template", "illustration")
            for i in items
        )
        else "mixed_assets",
        "evidence": {
            "observed": [
                f"3:4 拼图中 {len(boxes)} 件单品的可见遮罩测色"
                if rendered
                else "公开插画与预设色板"
                if public
                else "仅依据服装属性与标注色板"
            ],
            "inferred": ["真实肩部活动余量、领边露量和裤脚堆褶需镜前复核。"],
        },
        "one_fix": None,
        "after": None,
        "collage_url": None,
    }
    if any(i.get("assets", {}).get("cutout_mode") == "original" for i in items):
        result["evidence"]["inferred"].append(
            "未抠图的原片可能包含背景色，其领边明度取自衣物色板。"
        )
    return grade(result)


def fit(item):
    return rules.FIT_LEVEL.get(item.get("construction", {}).get("fit"), 0)


class Finding(BaseModel):
    code: Literal["C1", "C2", "C3", "C4", "C5"]
    severity: int = Field(ge=1, le=3)
    bbox: list[float] = Field(min_length=4, max_length=4)
    region: str
    seen: str
    why: str
    rule_ids: list[str]


def apply_vlm(result, reply, tryon=False):
    """Treat upstream data as untrusted. IDs, images, grade and actions stay server-controlled."""
    if not isinstance(reply, dict) or not isinstance(reply.get("dims"), dict):
        return False
    dims = {}
    for key, base in result["dims"].items():
        row = reply["dims"].get(key)
        if (
            not isinstance(row, dict)
            or type(row.get("score")) is not int
            or not 0 <= row["score"] <= 100
        ):
            return False
        dims[key] = dict(
            base, score=row["score"], note=clean(row.get("note"), base["note"])
        )
    if isinstance(reply.get("fatal"), list):
        findings = []
        for row in reply["fatal"][:5]:
            try:
                f = Finding.model_validate(row).model_dump()
            except ValidationError:
                continue
            x, y, w, h = f["bbox"]
            if not (0 <= x < x + w <= 1 and 0 <= y < y + h <= 1):
                continue
            region, title, ids, action = ISSUES[f["code"]]
            f.update(
                region=region,
                seen=clean(f["seen"], title),
                why=clean(f["why"], action),
                rule_ids=ids,
            )
            findings.append(f)
        if findings or not reply["fatal"]:
            result["fatal"] = findings
    if isinstance(reply.get("wear_actions"), list):
        result["wear_actions"] = [
            s for v in reply["wear_actions"] if (s := clean(v, ""))
        ] or result["wear_actions"]
    result.update(
        mode="vlm", dims=dims, headline=clean(reply.get("headline"), result["headline"])
    )
    result["evidence"]["observed"].append(
        "视觉模型核对拼图与两张参考图" + ("及本次试穿照" if tryon else "")
    )
    if tryon:
        result["evidence_level"] = "try_on"
    grade(result)
    return True
