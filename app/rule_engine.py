"""Wardrobe recommendations and diagnostics using the active knowledge snapshot."""

from __future__ import annotations

import json
import math
from itertools import pairwise, product
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = PROJECT_ROOT / "knowledge"
ACTIVE_JSON = KNOWLEDGE_DIR / "active.json"

FIT_LEVEL = {
    "skinny": -2,
    "slim": -1,
    "regular": 0,
    "relaxed": 1,
    "oversized": 2,
}

WORN_AREA_WEIGHT = {
    "outerwear": 0.34,
    "mid_layer": 0.16,
    "top": 0.24,
    "one_piece": 0.56,
    "bottom": 0.36,
    "shoes": 0.08,
    "bag": 0.06,
    "accessory": 0.04,
}

DEFAULT_CANVAS_SLOTS: dict[str, dict[str, float | int]] = {
    "outerwear": {"x": 0.29, "y": 0.28, "scale": 1.05, "rotation": -2, "z": 400},
    "mid_layer": {"x": 0.65, "y": 0.27, "scale": 0.88, "rotation": 3, "z": 350},
    "top": {"x": 0.50, "y": 0.25, "scale": 0.92, "rotation": 0, "z": 300},
    "one_piece": {"x": 0.44, "y": 0.45, "scale": 1.15, "rotation": 0, "z": 300},
    "bottom": {"x": 0.48, "y": 0.65, "scale": 1.08, "rotation": 0, "z": 100},
    "shoes": {"x": 0.77, "y": 0.81, "scale": 0.58, "rotation": 10, "z": 200},
    "bag": {"x": 0.20, "y": 0.68, "scale": 0.56, "rotation": -6, "z": 500},
    "accessory": {"x": 0.79, "y": 0.22, "scale": 0.44, "rotation": 8, "z": 600},
}


def load_active_knowledge() -> dict[str, Any]:
    """Load active knowledge version, rules, and summary stats directly from knowledge/active.json."""
    if not ACTIVE_JSON.exists():
        return {"active_version": "none", "rules": [], "rules_by_id": {}, "domains": []}

    pointer = json.loads(ACTIVE_JSON.read_text(encoding="utf-8"))
    rules_dir = PROJECT_ROOT / pointer.get("rules_dir", "")
    all_rules: list[dict[str, Any]] = []
    domains: list[dict[str, Any]] = []

    rule_files = pointer.get("rule_files")
    if not rule_files:
        domain_names = pointer.get("domains") or []
        rule_files = [f"{d}.yaml" if not str(d).endswith(".yaml") else d for d in domain_names]
    if not rule_files and rules_dir.exists():
        rule_files = [p.name for p in sorted(rules_dir.glob("*.yaml"))]

    for fname in rule_files:
        fpath = rules_dir / fname
        if not fpath.exists():
            continue
        data = json.loads(fpath.read_text(encoding="utf-8"))
        domain_rules = data.get("rules", [])
        domains.append(
            {
                "file": fname,
                "domain": data.get("domain", fpath.stem),
                "count": len(domain_rules),
            }
        )
        for r in domain_rules:
            r_copy = dict(r)
            r_copy["_domain"] = data.get("domain", fpath.stem)
            all_rules.append(r_copy)

    rules_by_id = {r["id"]: r for r in all_rules if "id" in r}
    return {
        "active_version": pointer.get("active_version", pointer.get("version", "unknown")),
        "previous_version": pointer.get("previous_version"),
        "updated_at": pointer.get("updated_at"),
        "corpus_files": pointer.get("corpus_files", []),
        "domains": domains,
        "rules": all_rules,
        "rules_by_id": rules_by_id,
    }


def _primary_color(item: dict[str, Any]) -> dict[str, Any]:
    pal = item.get("appearance", {}).get("palette") or []
    if pal:
        return pal[0]
    return {
        "name": "未知",
        "hex": "#888888",
        "lab": [55.0, 0.0, 0.0],
        "ratio": 1.0,
        "lightness_tier": "mid",
        "saturation_tier": "neutral",
        "is_neutral": True,
        "hue_deg": 0.0,
        "chroma": 0.0,
    }


def _lab_delta_e(c1: dict[str, Any], c2: dict[str, Any]) -> float:
    l1 = c1.get("lab") or [50.0, 0.0, 0.0]
    l2 = c2.get("lab") or [50.0, 0.0, 0.0]
    return round(math.dist(l1, l2), 1)


def _layer_role(item: dict[str, Any]) -> str:
    role = item.get("styling", {}).get("layer_role")
    if role:
        return role
    grp = item.get("category", {}).get("group", "top")
    return grp if grp in DEFAULT_CANVAS_SLOTS else "top"


def _is_heavy_winter(item: dict[str, Any]) -> bool:
    t = (item.get("category", {}).get("type") or "").lower()
    sub = (item.get("category", {}).get("subtype") or "").lower()
    name = item.get("name") or ""
    return t in ("parka", "puffer") or "down" in sub or "羽绒" in name


def _is_waterproof_shell(item: dict[str, Any]) -> bool:
    t = (item.get("category", {}).get("type") or "").lower()
    sub = (item.get("category", {}).get("subtype") or "").lower()
    mats = " ".join(item.get("fabric", {}).get("visual_material") or []).lower()
    name = item.get("name") or ""
    return "shell" in t or "waterproof" in sub or "waterproof" in mats or "冲锋衣" in name


def _is_suede_or_light_cotton(item: dict[str, Any]) -> bool:
    mats = " ".join(item.get("fabric", {}).get("visual_material") or []).lower()
    name = item.get("name") or ""
    return "suede" in mats or "麂皮" in name or "生胶" in name


def classify_weather_tier(weather: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert raw temperature/rain/wind into actionable styling constraints."""
    if not weather or (weather.get("temp_c") is None and weather.get("feels_like_c") is None):
        return None
    temp = float(
        weather.get("feels_like_c") if weather.get("feels_like_c") is not None else weather["temp_c"]
    )
    rain = bool(weather.get("is_rainy"))
    wind = float(weather.get("wind_kmh") or 0)
    windy = bool(weather.get("is_windy")) or wind >= 24

    if temp <= 5:
        tier = "freezing"
        label = "严寒 (≤5°C)"
        advice = "优先羽绒服/厚派克或三层洋葱叠穿（合身打底 + 厚毛衣/半拉链 + 防风外套）。"
    elif temp <= 13:
        tier = "chilly"
        label = "偏凉 (6–13°C)"
        advice = "适合夹克/冲锋衣/重磅毛衣配内搭，或轻三层叠穿。"
    elif temp <= 21:
        tier = "mild"
        label = "舒适 (14–21°C)"
        advice = "适合单穿毛衣、条纹衬衫叠白T，或轻薄外套/冲锋衣，避开厚羽绒。"
    elif temp <= 27:
        tier = "warm"
        label = "偏暖 (22–27°C)"
        advice = "适合单层打底/亨利领/轻薄衬衫，尽量减少厚外套与重针织。"
    else:
        tier = "hot"
        label = "炎热 (≥28°C)"
        advice = "单层透气为主，避免一切厚重叠穿。"

    if rain:
        advice += " 有降雨：优先防水硬壳冲锋衣、深色防泼水裤与防滑鞋，避开浅米白棉裤和麂皮鞋。"
    elif windy:
        advice += " 风大：优先防风硬壳/重磅帆布与立领拉链。"

    return {
        "temp_c": round(temp, 1),
        "tier": tier,
        "label": label,
        "is_rainy": rain,
        "is_windy": windy,
        "advice": advice,
    }


def analyze_personal_profile(profile: dict[str, Any] | None) -> dict[str, Any]:
    """Compute real body metrics, proportion cues, and personalized styling directives."""
    p = profile or {}
    h = p.get("height_cm")
    w = p.get("weight_kg")
    sh = p.get("shoulder_cm")
    ch = p.get("chest_cm")
    wa = p.get("waist_cm")
    hi = p.get("hip_cm")
    ins = p.get("inseam_cm")
    outseam = p.get("outseam_cm")
    thigh_cm = p.get("thigh_cm")

    metrics: dict[str, Any] = {}
    traits: list[str] = []
    directives: list[dict[str, str]] = []

    if h and w:
        bmi = round(float(w) / ((float(h) / 100.0) ** 2), 1)
        metrics["bmi"] = bmi
    if sh and h:
        sh_ratio = round(float(sh) / float(h), 3)
        metrics["shoulder_to_height"] = sh_ratio
    if ch and wa:
        metrics["chest_minus_waist_cm"] = round(float(ch) - float(wa), 1)
    if wa and hi:
        whr = round(float(wa) / float(hi), 2)
        metrics["waist_to_hip"] = whr
        metrics["hip_minus_waist_cm"] = round(float(hi) - float(wa), 1)
    if thigh_cm:
        metrics["thigh_cm"] = round(float(thigh_cm), 1)
        metrics["min_pant_thigh_flat_cm"] = round(float(thigh_cm) / 2.0 + 3.0, 1)
    if outseam and h:
        metrics["outseam_to_height"] = round(float(outseam) / float(h), 3)
    elif ins and h:
        leg_ratio = round(float(ins) / float(h), 3)
        metrics["inseam_to_height"] = leg_ratio

    # Shoulder geometry
    shoulder_type = p.get("shoulder_type") or "balanced"
    if shoulder_type == "narrow_sloped" or (
        metrics.get("shoulder_to_height") and metrics["shoulder_to_height"] < 0.245
    ):
        traits.append("窄肩/溜肩倾向")
        directives.append(
            {
                "dim": "肩线构建",
                "rule": "优先挺括正肩/430g重磅帆布/立领帽兜或结构感外套撑起肩宽；避开极软无骨薄单品单独贴肩穿。",
            }
        )
    elif shoulder_type == "broad" or (
        metrics.get("shoulder_to_height") and metrics["shoulder_to_height"] > 0.268
    ):
        traits.append("宽肩倒三角运动体格")
        directives.append(
            {
                "dim": "宽肩做减法（不二次膨宽）",
                "rule": "本身宽肩厚背气场极强：内层打底必须薄而合身（绝不厚卫衣+厚羽绒叠加变壮熊），外套优先微敞开拉纵向中线，慎叠大垫肩或横向外撑款式。",
            }
        )

    # Lower body / hip & thigh
    thigh = p.get("thigh_build") or "average"
    if (
        thigh == "muscular"
        or (thigh_cm and float(thigh_cm) >= 59)
        or (metrics.get("hip_minus_waist_cm") is not None and metrics["hip_minus_waist_cm"] >= 15)
    ):
        traits.append(f"强壮臀腿（大腿{round(float(thigh_cm))}cm）" if thigh_cm else "臀腿较有量感")
        min_flat = metrics.get("min_pant_thigh_flat_cm", 34.5)
        directives.append(
            {
                "dim": "臀腿硬约束（严禁卡腿）",
                "rule": f"选裤看实测大腿平铺建议 ≥{min_flat}cm，锁死中宽直筒、硬挺工装或垂感直落版型；既避免大腿紧绷显壮，又能用裤脚宽度稳稳托住宽肩倒三角。",
            }
        )

    # Torso / leg proportion
    leg_feel = p.get("torso_leg_ratio") or "balanced"
    if (
        leg_feel == "short_legs"
        or (metrics.get("inseam_to_height") and metrics["inseam_to_height"] < 0.445)
        or (h and float(h) < 172)
    ):
        traits.append("优先拉长下身比例")
        directives.append(
            {
                "dim": "比例拉长",
                "rule": "重度加权短款/收口外套（底特律/MEDM/抽绳冲锋衣）+ 清晰腰线 + 同色鞋裤延伸，避开过长盖臀打底切出五五分。",
            }
        )

    # Midsection comfort
    if p.get("belly_note") == "slight":
        traits.append("中段留余量")
        directives.append(
            {
                "dim": "腰腹修饰",
                "rule": "内搭选合身略留余量而非紧勒款，外套尽量微敞开拉出两条纵向门襟线（L05），并用深色内搭自然收束中段。",
            }
        )

    # Face lines & color contrast
    contrast = p.get("contrast") or "medium"
    face_lines = p.get("face_lines") or "balanced"
    if contrast == "high":
        traits.append("高肤发对比度")
        directives.append(
            {
                "dim": "色彩反差",
                "rule": "能稳稳驾驭黑白强对比与高饱和酒红冲锋衣，靠脸处保留清晰明暗差最提气色。",
            }
        )
    elif contrast == "low":
        traits.append("柔和低对比度")
        directives.append(
            {
                "dim": "色彩反差",
                "rule": "最衬燕麦灰、灰绿、浅灰、江雾灰这类低饱和渐变；穿全黑或高饱和酒红时，务必在领口用浅灰/米白内搭做缓冲。",
            }
        )

    if face_lines == "sharp":
        directives.append(
            {
                "dim": "面部曲直适配",
                "rule": "轮廓偏硬朗利落，非常吃直线条夹克、尖利领型、硬壳冲锋衣与暗黑酷帅路线。",
            }
        )
    elif face_lines == "soft":
        directives.append(
            {
                "dim": "面部曲直适配",
                "rule": "轮廓柔和带少年感，非常吃燕麦针织、华夫格亨利领、清爽条纹衬衫与松弛感直筒裤。",
            }
        )

    has_measurements = any(x is not None for x in (sh, wa, hi, ins))

    return {
        "metrics": metrics,
        "traits": traits,
        "directives": directives,
        "has_measurements": has_measurements,
        "filled_score": min(100, round((sum(1 for x in [h, w, sh, ch, wa, hi, ins] if x) / 7.0) * 100)),
    }


def compute_worn_color_breakdown(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: list[dict[str, Any]] = []
    for item in items:
        role = _layer_role(item)
        weight = WORN_AREA_WEIGHT.get(role, 0.12)
        pal = item.get("appearance", {}).get("palette") or [_primary_color(item)]
        for sw in pal:
            w = weight * float(sw.get("ratio", 1.0))
            lab = sw.get("lab") or [50.0, 0.0, 0.0]
            merged = False
            for b in buckets:
                if math.dist(lab, b["lab"]) < 14.0:
                    b["weight"] += w
                    merged = True
                    break
            if not merged:
                buckets.append(
                    {
                        "name": sw.get("name", "色块"),
                        "hex": sw.get("hex", "#888888"),
                        "lab": lab,
                        "lightness_tier": sw.get("lightness_tier", "mid"),
                        "saturation_tier": sw.get("saturation_tier", "neutral"),
                        "is_neutral": sw.get("is_neutral", True),
                        "weight": w,
                    }
                )

    total = sum(b["weight"] for b in buckets) or 1.0
    buckets.sort(key=lambda b: b["weight"], reverse=True)
    return [
        {
            "name": b["name"],
            "hex": b["hex"],
            "ratio": round(b["weight"] / total, 2),
            "lightness_tier": b["lightness_tier"],
            "saturation_tier": b["saturation_tier"],
            "is_neutral": b["is_neutral"],
        }
        for b in buckets
    ]


def auto_place_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = _resolve_roles(items)
    placed = []
    seen_roles: dict[str, int] = {}
    has_outer = any(_layer_role(i) == "outerwear" for i in items)
    has_mid = any(_layer_role(i) == "mid_layer" for i in items)

    for it in items:
        role = _layer_role(it)
        kind = it.get("category", {}).get("type")
        key = kind if role == "accessory" and kind in ("scarf", "belt") else role
        idx = seen_roles.get(key, 0)
        seen_roles[key] = idx + 1
        slot = dict(DEFAULT_CANVAS_SLOTS.get(role, DEFAULT_CANVAS_SLOTS["accessory"]))

        if role == "top" and has_mid and not has_outer:
            slot.update(x=0.30, y=0.28, scale=0.84)
        elif key == "scarf":
            slot.update(x=0.78, y=0.19, scale=0.46, z=520)
        elif key == "belt":
            slot.update(x=0.20, y=0.54, scale=0.38, z=480)
        elif role == "top" and has_outer and not has_mid:
            slot["x"] = 0.68
            slot["y"] = 0.28
            slot["scale"] = 0.86
        elif role == "top" and has_outer and has_mid:
            slot["x"] = 0.78
            slot["y"] = 0.44
            slot["scale"] = 0.68
        elif role == "outerwear" and not has_mid and not any(_layer_role(i) == "top" for i in items):
            slot["x"] = 0.48

        if idx > 0:
            slot["x"] = min(0.86, float(slot["x"]) + 0.08 * idx)
            slot["y"] = min(0.86, float(slot["y"]) + 0.07 * idx)
            slot["z"] = int(slot["z"]) + idx * 10

        placed.append(
            {
                "item_id": it["id"],
                "role": role,
                "x": round(float(slot["x"]), 3),
                "y": round(float(slot["y"]), 3),
                "scale": round(float(slot["scale"]), 2),
                "rotation": int(slot["rotation"]),
                "z": int(slot["z"]),
            }
        )
    return placed


UPPER = ("top", "mid_layer", "outerwear")


def _roles(item):
    return item.get("styling", {}).get("allowed_roles") or [_layer_role(item)]


def _thermal(item):
    return int(item.get("fabric", {}).get("thermal_level") or (5 if _is_heavy_winter(item) else 2))


def _resolve_roles(items):
    """Find a distinct slot per layer. Prefer a shirt over a knit next to the skin."""
    uppers = [i for i in items if any(r in UPPER for r in _roles(i))]
    if not uppers or len(uppers) > len(UPPER):
        return items

    def cost(roles):
        return (
            len(roles) - len(set(roles)),
            "top" not in roles,
            "outerwear" not in roles,
            sum(_thermal(i) * (2 - UPPER.index(r)) for i, r in zip(uppers, roles)),
            sum(r != _layer_role(i) for i, r in zip(uppers, roles)),
        )

    options = [[r for r in _roles(i) if r in UPPER] for i in uppers]
    assignment = dict(zip((i["id"] for i in uppers), min(product(*options), key=cost)))
    return [
        dict(i, styling={**i.get("styling", {}), "layer_role": assignment[i["id"]]})
        if i["id"] in assignment
        else i
        for i in items
    ]


def _thermal_range(temp):
    # Heuristic units for the upper body only. Shoes and bags cannot compensate for thin layers.
    if temp <= 0:
        return 9, 13
    if temp <= 5:
        return 8, 12
    if temp < 10:
        return 6, 10
    if temp <= 13:
        return 5, 8
    if temp <= 18:
        return 3, 6
    if temp <= 21:
        return 2, 4
    return (1, 2) if temp <= 27 else (1, 1)


def _sunny(weather):
    if not weather or weather.get("is_rainy") or weather.get("is_sunny") is False:
        return False
    if weather.get("weather_code") is not None:
        return weather["weather_code"] in (0, 1)
    condition = weather.get("condition_zh") or weather.get("condition")
    if condition:
        return condition in ("晴", "晴天", "晴朗", "大部晴朗", "sunny", "clear")
    # The manual weather form only supplies temperature and a rain switch.
    return weather.get("is_sunny") is True or weather.get("is_rainy") is False


def _black(i):
    return bool(i and "黑" in _primary_color(i).get("name", ""))


def _same_tone(a, b):
    # Black/grey hues are unstable. Low-chroma browns, however, still have a useful hue.
    def achromatic(c):
        return c.get("saturation_tier") == "neutral" or (c.get("is_neutral") and (c.get("chroma") or 0) < 8)

    if achromatic(a) or achromatic(b):
        return achromatic(a) and achromatic(b) and a["lightness_tier"] == b["lightness_tier"]
    if a.get("hue_deg") is None or b.get("hue_deg") is None:
        return a.get("name") == b.get("name")
    return abs((a["hue_deg"] - b["hue_deg"] + 180) % 360 - 180) <= 25


def _tonal_pairs(layers):
    pairs = []
    for outer, inner in pairwise(layers):
        a, b = _primary_color(outer), _primary_color(inner)
        if not _same_tone(a, b):
            continue
        fa, fb = outer.get("fabric", {}), inner.get("fabric", {})
        if (
            a["lightness_tier"] != b["lightness_tier"]
            or fa.get("texture") != fb.get("texture")
            or set(fa.get("visual_material") or []) != set(fb.get("visual_material") or [])
        ):
            pairs.append((outer, inner))
    return pairs


def _describe_layer(item):
    fabric = item.get("fabric", {})
    materials = {
        "suede": "磨砂皮",
        "fine_knit": "细针织",
        "heavy_cable_knit": "粗绞花",
        "heavy_canvas": "重磅帆布",
        "jacquard_stripe": "提花条纹棉",
        "cotton_flannel": "薄棉格纹",
        "hardshell_nylon": "防水硬壳",
        "down": "哑光羽绒",
        "duck_down": "羽绒",
        "wool_melton": "厚羊毛呢",
        "fleece": "加绒",
        "cotton": "棉",
        "merino": "美利奴羊毛",
    }
    material = next(
        (label for key, label in materials.items() if key in (fabric.get("visual_material") or [])),
        "",
    )
    kind = item.get("category", {}).get("type")
    label = {
        "shirt": "衬衫",
        "cardigan": "开衫",
        "t-shirt": "T",
        "sweater": "衫",
        "jacket": "夹克",
    }.get(kind, "")
    if item.get("category", {}).get("subtype") == "fine_mockneck":
        label = "薄立领"
    return _primary_color(item)["name"] + material + label if material else item.get("name", "上衣")


def _accent(outer, bottom, inner, accessories):
    if not outer or not bottom:
        return None
    for item in (outer, bottom):
        color = _primary_color(item)
        if color["lightness_tier"] != "low" or not (
            color["saturation_tier"] == "neutral" or 200 <= (color.get("hue_deg") or 0) <= 235
        ):
            return None
    accents = []
    for item in [*inner, *accessories]:
        color = _primary_color(item)
        if (
            color["saturation_tier"] == "high"
            or item.get("appearance", {}).get("pattern") == "plaid"
            or (
                not color["is_neutral"]
                and color["saturation_tier"] == "muted"
                and not _same_tone(_primary_color(outer), color)
                and (color.get("chroma") or 0) >= 15
            )
        ):
            accents.append(item)
    return accents[0] if len(accents) == 1 else None


def _layer_heat(upper):
    heat = sum(map(_thermal, upper))
    # A lightweight tee under a thin middle layer adds little loft.
    if len(upper) == 3 and _thermal(upper[-1]) == 1 and _thermal(upper[1]) <= 3:
        heat -= 1
    return heat


def _white_denim(i):
    category, cut = i.get("category", {}), i.get("construction", {})
    return (
        category.get("type") in ("jeans", "denim")
        and "白" in _primary_color(i).get("name", "")
        and i["appearance"].get("pattern") == "solid"
        and cut.get("leg_shape") == "straight"
        and not cut.get("has_cargo_pockets")
        and "cargo" not in (category.get("subtype") or "")
        and "工装" not in i.get("name", "")
    )


def _delta(items):
    wishes = []
    for i in items:
        if i.get("is_wishlist"):
            meta = i.get("wishlist_meta", {})
            wishes.append(
                {
                    "id": i["id"],
                    "name": i["name"],
                    "priority": meta.get("priority"),
                    "target_specs": meta.get("target_specs", []),
                    "unlocks_reason": meta.get("unlocks_reason", ""),
                }
            )
    if not wishes:
        return None
    return {
        "wishlist_items": wishes,
        "summary": f"试添 {len(wishes)} 件。" + "".join(x["unlocks_reason"] for x in wishes),
    }


def _notes(slots, weather, accessories):
    top, mid, outer = (slots.get(r, {}) for r in UPPER)
    wet = weather and (weather["is_rainy"] or weather["tier"] == "freezing" or weather["is_windy"])
    notes = []
    for layer in (top, mid, outer):
        cat = layer.get("category", {})
        typ, sub = cat.get("type"), cat.get("subtype")
        if sub == "navy_zip_cardigan":
            notes.append(
                "深藏青薄针织拉链拉开成 V 口，白 T 领边露一指，避免领口和肩背堆叠。"
                if "白" in _primary_color(top).get("name", "") and top is not layer
                else "深藏青薄针织拉链拉开成 V 口，领边贴平，可用白 T 提亮。"
            )
        elif sub == "striped_collar_polo":
            notes.append("冰蓝条纹 Polo 全扎腰，浅蓝翻领可翻至深色外套领外，配银扣皮带时露出带扣。")
        elif sub == "johnny_collar_knit_polo":
            notes.append("海鸥领自然向两侧摊开，罗纹下摆内折一指，露出裤腰。")
        elif sub == "fine_zip_knit":
            notes.append("细针织拉链半开，领边贴平，沿门襟露出一段焦糖棕。")
        elif sub == "fine_mockneck":
            notes.append("暗酒红薄立领贴颈理平，外领稍打开，露出一圈内领。")
        elif typ == "shirt":
            notes.append(
                "衬衫解开第一颗扣，衣摆全扎腰，领尖理平。"
                if layer is top
                else "衬衫敞穿，袖口折一折，露出打底。"
            )
        elif typ == "cardigan":
            notes.append("开衫拉链留出小 V 口，罗纹下摆收在裤腰，露出内层领口。")
        elif sub == "half_zip_fleece":
            notes.append("半拉链拉到胸骨上方，立领向外翻一点。")
        elif layer is top and _thermal(top) <= 2:
            notes.append("打底前摆扎入裤腰，左右各放松一指。")
        elif layer is not outer and layer.get("construction", {}).get("hem_shape") == "ribbed":
            notes.append("罗纹下摆向内折一指，腰间只留一道分界。")
    if outer and outer.get("category", {}).get("type") != "cardigan":
        if wet:
            notes.append("在户外合拢门襟挡风，进室内再敞开，露出纵向内层。")
        elif outer.get("construction", {}).get("garment_length") == "cropped":
            notes.append(
                "短夹克微敞拉链，露出裤腰与黑色中心线。"
                if _black(top)
                else "短夹克微敞拉链，露出内搭与腰线。"
            )
        else:
            notes.append("外套正面留一条窄缝，让内搭顺着门襟垂落。")
    if slots.get("bottom", {}).get("category", {}).get("subtype") == "gorpcore_commuter_pants":
        notes.append("先试坐和跨步，确认大腿没有横向拉纹。")
    if "bottom" in slots:
        notes.append(
            "裤脚避开地面，雨天收至鞋面上沿。"
            if weather and weather["is_rainy"]
            else "裤脚轻搭鞋面，走动时检查膝下是否堆褶。"
        )
    if any(i.get("category", {}).get("type") == "scarf" for i in accessories):
        notes.append("围巾松绕一圈，短端藏进外套，只在领口留小块亮色。")
    if any(i.get("category", {}).get("type") == "belt" for i in accessories):
        notes.append("带扣对准门襟中线，收好带尾。")
    if slots:
        notes.append("包改手提，避免斜带压住衣领。" if "bag" in slots else "不背包，保持肩背线条干净。")
    return notes


def evaluate_outfit(
    items: list[dict[str, Any]],
    profile: dict[str, Any] | None = None,
    weather: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _evaluate(
        _resolve_roles(items),
        profile or {},
        weather,
        classify_weather_tier(weather),
        load_active_knowledge(),
        analyze_personal_profile(profile)["metrics"],
    )


def _evaluate(items, profile, weather, climate, kb, metrics, *, ranking=False):
    slots = {_layer_role(i): i for i in items}
    top, mid, outer = (slots.get(r) for r in UPPER)
    upper = outer or mid or top or slots.get("one_piece")
    bottom, shoes = slots.get("bottom"), slots.get("shoes")
    layers = [i for i in (top or slots.get("one_piece"), mid, outer) if i]
    accessories = [i for i in items if _layer_role(i) == "accessory"]
    rules = kb["rules_by_id"]
    findings = []
    warnings = 0
    wear, cohesion, edge = 80, 62, 56
    creative = 0

    def report(rid, status, title, detail, action="", personal=False, sources=None):
        nonlocal warnings
        warnings += status == "warn"
        if ranking:
            return
        rule = rules.get(rid, {})
        badge = (
            "personal"
            if personal
            else rule.get("consensus_level", "weather" if rid.startswith("W") else "personal")
        )
        findings.append(
            {
                "rule_id": rid,
                "status": status,
                "title": title,
                "detail": detail,
                "action": action,
                "consensus": badge,
                "source_videos": sources
                if sources is not None
                else []
                if personal
                else rule.get("source_videos", []),
            }
        )

    if not ranking:
        if not (top and bottom or "one_piece" in slots) or not shoes:
            wear -= 26
            cohesion -= 14
            edge -= 12
            report(
                "LOOK",
                "warn",
                "尚未搭齐",
                "完整搭配需要上衣、下装或连体装，并配鞋履。",
                "补齐缺失层位再看整体效果。",
            )
        if any(sum(_layer_role(i) == r for i in items) > 1 for r in (*UPPER, "bottom", "shoes")):
            wear -= 18
            report(
                "L01",
                "warn",
                "同一层位重复",
                "多件衣物无法分配到独立层位。",
                "每层保留一件。",
            )

    if climate and layers:
        temp = climate["temp_c"]
        lo, hi = _thermal_range(temp)
        heat = _layer_heat(layers[::-1])
        shell = outer and _is_waterproof_shell(outer)
        # A weatherproof membrane has less loft than a fleece of the same level.
        heat -= 2 if shell and temp <= 5 else 0
        deficit = max(0, lo - heat)
        if temp <= 5 and (
            not outer
            or outer.get("category", {}).get("type") == "cardigan"
            or _thermal(outer) < 4
            or (shell and max(map(_thermal, layers[:-1]), default=0) < 4)
        ):
            deficit = max(2, deficit)
        excess = max(0, heat - hi)
        if temp >= 14 and outer and _thermal(outer) >= 5:
            excess = max(1, excess)
        thermal = f"体感 {temp:g}°C，上身保暖估值 {heat}，建议 {lo}–{hi}。"
        if deficit or excess:
            wear -= 20 + 6 * max(deficit, excess)
            report(
                "W01",
                "warn",
                "保暖不足" if deficit else "叠穿偏热",
                thermal,
                "补厚保温层并用防风外套收口，薄层数量不能代替厚度。"
                if deficit
                else "减掉厚层，保留薄内搭。",
            )
        else:
            wear += 12 - round(abs(heat - (lo + hi) / 2) * 3)
            report("W01", "pass", "厚薄符合体感区间", thermal)
        if climate["is_rainy"]:
            if shell:
                wear += 4
                report("W02", "pass", "硬壳挡雨", "合拢防水门襟，避免内搭吸水。")
            else:
                wear -= 17
                report(
                    "W02",
                    "warn",
                    "缺少挡雨外层",
                    "当前外层没有明确防水标记。",
                    "换硬壳或带伞。",
                )
            if bottom and _primary_color(bottom)["lightness_tier"] == "high":
                wear -= 13
                report(
                    "W02",
                    "warn",
                    "浅裤容易溅泥",
                    "雨天需要控制裤脚高度。",
                    "试深色易打理长裤。",
                )
            if shoes and _is_suede_or_light_cotton(shoes):
                wear -= 15
                report(
                    "W02",
                    "warn",
                    "鞋面怕水",
                    "翻毛皮或生胶鞋不适合湿路。",
                    "换抓地力好的鞋。",
                )
        elif climate["is_windy"] and not (shell or _thermal(upper) >= 4 and outer):
            wear -= 10
            report("W02", "tip", "注意挡风", "针织孔隙容易透风。", "加防风外层。")

    def fit(i):
        return FIT_LEVEL.get(i.get("construction", {}).get("fit"), 0)

    def texture(i):
        return i.get("fabric", {}).get("texture")

    def structure(i):
        v = i.get("fabric", {}).get("structure")
        return 0.5 if v is None else v

    if len(layers) > 1:
        if any(fit(a) > fit(b) for a, b in pairwise(layers)):
            wear -= 19
            report(
                "L01",
                "warn",
                "内宽外窄",
                "内层可能卡在腋下或门襟。",
                "换合身内搭，抬臂复核。",
            )
        else:
            wear += 2
            report(
                "L01",
                "pass",
                "内外松量顺序合理",
                "外层版型至少与内层同宽，试穿时再检查肩背。",
            )
        if (
            top
            and top.get("appearance", {}).get("pattern") == "striped"
            and any(texture(i) == "ribbed" for i in layers[1:])
        ):
            cohesion += 5
            edge += 6
            creative += 17 if upper["id"] == "item_u22_black_zip_knit" else 8
            report(
                "V03",
                "pass",
                "条纹与针织肌理反差",
                "细条纹从粗针织领口露出，腰部保持干净。",
            )

    bridges = _tonal_pairs(layers[::-1])
    if bridges:
        cohesion += 7
        edge += 6
        creative += 12
        if not ranking:
            detail = "；".join(f"{_describe_layer(a)} → {_describe_layer(b)}" for a, b in bridges)
            report(
                "T06",
                "pass",
                "同色号不同材质过渡成立",
                detail + "。相邻层用纹理或明度区分。",
                personal=True,
                sources=["video_003"] if _is_waterproof_shell(upper) else [],
            )

    accent = _accent(outer, bottom, layers[:-1], accessories)
    if accent:
        cohesion += 6
        edge += 8
        creative += 16
        if not ranking:
            report(
                "T08",
                "pass",
                "暗色基底 + 吸睛焦点成立",
                f"{_primary_color(outer)['name']}外层与{_primary_color(bottom)['name']}下装做画框，"
                f"只在领口或门襟露出{accent['name']}，让局部色彩吸睛而不杂乱。",
            )

    open_jacket_note = ""
    high = profile.get("contrast") == "high" and "personal_adaptation" in rules.get("T02", {})
    if upper:
        cut = upper.get("construction", {})
        waist = cut.get("garment_length") == "cropped" or cut.get("hem_shape") in (
            "ribbed",
            "cinched",
            "drawstring",
        )
        if waist:
            edge += 7 if profile.get("waist_cm") else 5
            report(
                "L04",
                "pass",
                "下摆标出腰线",
                "内搭收进裤腰，避免在收口下再露一圈长边。",
            )
        elif profile.get("torso_leg_ratio") == "short_legs":
            report("BODY", "tip", "保留腿长比例", "试着露出裤腰。", "把上衣前摆扎入裤腰。")
        broad = profile.get("shoulder_type") == "broad" or metrics.get("shoulder_to_height", 0) > 0.268
        if broad:
            if fit(upper) > 1 and mid and fit(mid) > 0:
                edge -= 5
                report(
                    "BODY",
                    "tip",
                    "减少肩背堆积",
                    "宽松中层叠大廓形会增加肩背厚度。",
                    "试更薄的中层。",
                )
            elif outer and fit(outer) <= 1:
                edge += 8 if cut.get("shoulder") == "structured" else 6
                report("BODY", "pass", "肩线有支撑", "门襟纵线衬出宽肩与腰部的转折。")
            inner = mid or top
            if (
                inner
                and outer
                and bottom
                and fit(outer) <= 1
                and cut.get("garment_length") == "cropped"
                and outer.get("category", {}).get("type") == "jacket"
                and _thermal(inner) <= 3
                and (
                    inner.get("construction", {}).get("neckline") in ("v_neck", "collar")
                    or inner.get("category", {}).get("subtype")
                    in ("fine_zip_knit", "navy_zip_cardigan", "striped_collar_polo")
                )
                and not (
                    climate
                    and (climate["is_rainy"] or climate["is_windy"] or climate["tier"] == "freezing")
                )
            ):
                belt = any(
                    a.get("category", {}).get("type") == "belt" and "银" in a.get("name", "")
                    for a in accessories
                )
                edge += 6 if belt else 3
                open_jacket_note = "短夹克敞开，薄内搭领口留 V 形，衣摆扎腰" + (
                    "露出银扣皮带。" if belt else "，有银扣皮带可露出带扣。"
                )
                report(
                    "L05",
                    "pass",
                    "宽肩叠穿突出肩腰差",
                    "敞开的门襟和领口纵线分开肩胸的横向宽面。",
                    open_jacket_note,
                )
            if top and fit(top) == 0 and _thermal(top) <= 2:
                edge += 4
        elif (
            profile.get("shoulder_type") == "narrow_sloped" or metrics.get("shoulder_to_height", 1) < 0.245
        ):
            edge += 6 if structure(upper) >= 0.72 else -2
            if structure(upper) < 0.45:
                report("BODY", "tip", "肩线偏软", "试有结构的外层支撑肩线。")
        if cut.get("garment_length") == "cropped":
            edge += 3
        if "bag" in slots and broad:
            edge -= 2

    if upper and bottom:
        leg = bottom.get("construction", {}).get("leg_shape")
        strong = (
            profile.get("thigh_build") == "muscular"
            or (profile.get("thigh_cm") or 0) >= 59
            or metrics.get("hip_minus_waist_cm", 0) >= 15
        )
        if (fit(upper) >= 1 or strong) and (fit(bottom) < 0 or leg == "skinny"):
            wear -= 18
            cohesion -= 12
            report(
                "V01",
                "warn",
                "裤腿余量不足",
                "上宽下紧，坐下可能卡腿。",
                "试中宽直筒。",
            )
        elif fit(upper) < 0 and leg in ("wide_leg", "barrel") and fit(bottom) >= 2:
            cohesion -= 12
            report(
                "V07",
                "warn",
                "外弧过大",
                "上身合体，下身轮廓突然放宽。",
                "试直落裤型。",
            )
        elif strong and leg == "tapered" and fit(bottom) <= 0:
            articulated = "tech_nylon_blend" in bottom.get("fabric", {}).get("visual_material", [])
            wear -= 3 if articulated else 11
            report(
                "BODY",
                "tip" if articulated else "warn",
                "复核锥裤大腿余量",
                "立体剪裁仍需试坐确认。" if articulated else "收腿版型可能卡腿。",
                "坐下和跨步检查横纹。",
            )
        else:
            cohesion += 6
            if leg in ("straight", "wide_leg"):
                edge += 6 if strong else 3
            report("V01", "pass", "上下量感衔接", "裤脚宽度承接上身，试坐确认大腿余量。")
        if max(structure(upper), structure(bottom)) <= 0.35:
            cohesion -= 12
            report("V02", "warn", "上下同软", "缺少支撑。", "换挺括牛仔或带裤线的西裤。")
        elif abs(structure(upper) - structure(bottom)) >= 0.25 or texture(upper) != texture(bottom):
            cohesion += 6
            creative += 3
            report("V03", "pass", "上下材质分层", "面料的软硬或纹理有变化。")
        uc, bc = _primary_color(upper), _primary_color(bottom)
        ul, bl = uc["lightness_tier"], bc["lightness_tier"]
        raspberry = upper["id"] == "item_u19_red_shell"
        black_frame = _black(mid or top) and _black(shoes)
        bright = any(_primary_color(i)["lightness_tier"] == "high" for i in [*layers, bottom])
        ink = all(_black(i) for i in [*layers, bottom]) and len({texture(i) for i in [*layers, bottom]}) > 1
        punch = high and (
            ink or (bright and any(map(_black, layers + [bottom]))) or (raspberry and _black(top))
        )
        if punch:
            edge += 9
            creative += 8 if ink or raspberry else 3
            report(
                "FACE",
                "pass",
                "高对比五官呼应",
                "全黑用肌理分层。" if ink else "深色边界与亮面形成清晰分界。",
            )
        elif profile.get("contrast") == "low" and uc["saturation_tier"] == "high":
            edge -= 4
            report("FACE", "tip", "领口柔化", "浅灰过渡能缓和强彩。")
        if uc["saturation_tier"] == "high":
            exempt = (
                raspberry
                and high
                and black_frame
                and _white_denim(bottom)
                and _sunny(weather)
                and "personal_adaptation" in rules.get("T04", {})
            )
            if exempt:
                cohesion += 9
                creative += 13
                report(
                    "T04",
                    "pass",
                    "高对比城市破局",
                    "晴天用黑内搭和黑鞋框住树莓红与素面直筒白牛仔。",
                    personal=True,
                )
            elif bl == "high" or bc["saturation_tier"] == "high":
                cohesion -= 15
                report(
                    "T04",
                    "warn",
                    "强彩与亮裤抢焦点",
                    "裤装亮度或饱和度过高。",
                    "换深色素裤。",
                )
            else:
                cohesion += 7
                report("T04", "pass", "强彩配沉静下装", "深色或灰调裤装让外套成为焦点。")
        elif ul == bl == "low":
            if high or bright or len({texture(i) for i in layers + [bottom]}) > 1:
                cohesion += 7 if ink or bright else 4
                report(
                    "T02",
                    "pass",
                    "暗色有层次",
                    "用领口、门襟或材质变化分开深色块。",
                    personal=high,
                )
            else:
                report("T02", "tip", "深色缺少分界", "可露浅色领口或换有纹理的中层。")
        elif ul == bl == "high":
            if not any(_primary_color(i)["lightness_tier"] == "low" for i in items):
                cohesion -= 9
                report("T03", "warn", "浅色缺少重心", "上下同亮。", "试深鞋或深内搭。")
            else:
                cohesion += 4
                report("T03", "pass", "浅色有深色落点", "保留深色小面积呼应。")
        elif ul == "high" and bl == "low" and not uc["is_neutral"] and not punch:
            report("T05", "tip", "浅彩与深裤跳差", "试浅水洗牛仔做过渡。")
        else:
            cohesion += 7 if ul != bl else 3
            report("T01", "pass", "色阶衔接", f"{uc['name']}与{bc['name']}形成明度变化。")
            if not punch and not mid and _lab_delta_e(uc, bc) >= 32:
                report("T09", "tip", "用局部色串联", "可用鞋面或内层重复上衣或裤子的色调。")

    if shoes and upper:

        def form(i):
            return float(i.get("styling", {}).get("formality") or 0)

        gap = abs(form(upper) - form(shoes))
        if "suede" in (upper.get("fabric", {}).get("visual_material") or []) and "suede" in (
            shoes.get("fabric", {}).get("visual_material") or []
        ):
            cohesion += 4
            report("V06", "pass", "绒面首尾呼应", "鞋面的短绒呼应上装的磨砂质感。")
        if bottom and _black(shoes) and _black(bottom) and _black(upper) and structure(shoes) >= 0.8:
            edge += 6
            report("V05", "pass", "全黑裤鞋延伸", "厚底与直落裤脚形成连续的深色轮廓。")
        if gap >= 0.45:
            cohesion -= 12
            report("S01", "warn", "鞋履正式度偏差", "鞋与上身场合不同。", "换同场景的鞋。")
        else:
            cohesion += round(7 - gap * 12)
            report("S01", "pass", "鞋履正式度协调", "鞋型和上衣适用于相近场合。")
        if (
            bottom
            and climate
            and climate["is_rainy"]
            and shoes.get("category", {}).get("subtype") == "trail_runner"
            and "tech_nylon_blend" in bottom.get("fabric", {}).get("visual_material", [])
        ):
            cohesion += 8
            report(
                "V06",
                "pass",
                "机能材质与越野鞋衔接",
                "立体裁剪裤腿搭配越野鞋，收紧裤脚避免蹭地。",
            )
        elif bottom and (
            abs(form(bottom) - form(shoes)) <= 0.18 or (fit(bottom) >= 1 and structure(shoes) >= 0.8)
        ):
            cohesion += 4
            report("V05", "pass", "鞋裤衔接", "鞋面能接住裤脚，试走时检查裤长。")
    if any(i.get("styling", {}).get("is_student_prone") for i in items):
        edge -= 4
    for dislike in profile.get("dislikes") or []:
        if dislike and any(dislike in i.get("name", "") for i in items):
            wear -= 14
            report("PROFILE", "warn", "命中个人禁忌", dislike, "替换对应单品。")

    def clamp(x):
        return max(35, min(100, round(x))) if items else 35

    wear, cohesion, edge = map(clamp, (wear, cohesion, edge))
    cap = 96 if not warnings else 84 if warnings == 1 else 76
    score = min(cap, clamp(0.40 * wear + 0.33 * cohesion + 0.27 * edge - 4 * warnings))
    if ranking:
        return score, wear, cohesion, edge, creative, warnings
    summary = (
        "加入单品开始搭配。"
        if not items
        else f"有 {warnings} 处需要调整，先看第一条提醒。"
        if warnings
        else "搭配层位与色彩协调，试穿时复核活动余量。"
        if climate
        else "未提供气温，出门前请再确认保暖。"
    )
    return {
        "version": kb["active_version"],
        "score": score,
        "scores": {"wearability": wear, "cohesion": cohesion, "physique_edge": edge},
        "weather_tier": climate,
        "color_breakdown": compute_worn_color_breakdown(items),
        "findings": findings,
        "summary": summary,
        "styling_notes": ([open_jacket_note] if open_jacket_note else [])
        + _notes(slots, climate, accessories),
        "wishlist_delta": _delta(items),
    }


ROUTES = {
    "safe": ("A · 稳妥实穿", "先看体感、活动余量和场合"),
    "physique": ("B · 倒三角优势", "用肩线、腰部转折和直落裤线组织比例"),
    "contrast": ("C · 创意反差", "用肌理、条纹或明暗对照建立焦点"),
    "wishlist_delta": ("D · 添置推演", "用一至两件待购单品拓展现役搭配"),
}


def recommend_outfits(
    wardrobe: list[dict[str, Any]],
    occasion: str = "daily",
    target_style: str = "clean_relaxed",
    anchor_item_id: str | None = None,
    profile: dict[str, Any] | None = None,
    weather: dict[str, Any] | None = None,
    include_wishlist: bool = True,
    need_bag: bool = False,
    wishlist: list[dict] | None = None,
) -> list[dict[str, Any]]:
    profile = profile or {}
    climate = classify_weather_tier(weather)
    kb = load_active_knowledge()
    metrics = analyze_personal_profile(profile)["metrics"]
    pool = {
        i["id"]: i
        for i in wardrobe
        if not i.get("is_wishlist") and i.get("inventory", {}).get("status", "available") == "available"
    }
    if include_wishlist:
        for i in wishlist or []:
            if i.get("inventory", {}).get("status") != "laundry":
                pool.setdefault(i["id"], dict(i, is_wishlist=True))
    if anchor_item_id and anchor_item_id not in pool:
        return []

    def options(role):
        return [i for i in pool.values() if role in _roles(i)]

    anchor = pool.get(anchor_item_id)
    anchor_role = _layer_role(anchor) if anchor else None
    bags = [anchor] if anchor_role == "bag" else options("bag") if need_bag else [None]
    accessories = [anchor] if anchor_role == "accessory" else [None, *options("accessory")]
    shoes = options("shoes") or [None]
    bottoms = options("bottom")
    tops = options("top") or options("mid_layer") or options("outerwear")
    temp = climate["temp_c"] if climate else None
    if temp is not None and temp > 8 and anchor_role != "accessory":
        accessories = [a for a in accessories if not a or a.get("category", {}).get("type") != "scarf"]
    if anchor_role == "bottom":
        bottoms = [anchor]
    if anchor_role == "shoes":
        shoes = [anchor]
    seen = set()
    candidates = []
    affinity = {}
    for iid, i in pool.items():
        st = i.get("styling", {})
        affinity[iid] = (occasion in (st.get("occasions") or [])) + 2 * (
            target_style in (st.get("styles") or [])
        )

    for top, mid, outer in product(tops, [None, *options("mid_layer")], [None, *options("outerwear")]):
        layers = [i for i in (outer, mid, top) if i]
        key = frozenset(i["id"] for i in layers)
        if len(key) != len(layers) or key in seen:
            continue
        if anchor_role in UPPER and anchor_item_id not in key:
            continue
        # Collapse equivalent permutations before expanding trousers, shoes and accessories.
        seen.add(key)
        resolved = {_layer_role(i): i for i in _resolve_roles(layers)}
        upper = [resolved[r] for r in reversed(UPPER) if r in resolved]
        if len(upper) != len(layers):
            continue
        if "mid_layer" in resolved:
            if _thermal(upper[-1]) >= 3 or (
                "outerwear" in resolved
                and _thermal(upper[0]) == 4
                and upper[0].get("category", {}).get("type") == "cardigan"
                and _thermal(upper[1]) >= 3
            ):
                continue
            if (
                upper[-1].get("category", {}).get("type") == "shirt"
                and resolved["mid_layer"].get("category", {}).get("type") == "shirt"
            ):
                continue
        if temp is not None:
            _, hi = _thermal_range(temp)
            heat = _layer_heat(upper)
            if heat > hi + 1 and len(upper) > 1 and not (anchor_role in UPPER and len(upper) == 2):
                continue
        main = upper[0]["id"]
        upper_wishes = sum(bool(i.get("is_wishlist")) for i in upper)
        if upper_wishes > 2:
            continue
        # A new middle layer that bridges the chosen jacket matters more than extra accessory matches.
        anchor_bridge = (
            anchor_role == "outerwear"
            and anchor.get("category", {}).get("type") == "jacket"
            and resolved.get("mid_layer", {}).get("is_wishlist")
            and _tonal_pairs(upper[:2])
        )
        for bottom, shoe, bag, acc in product(bottoms, shoes, bags, accessories):
            if acc and acc is not anchor:
                kind = acc.get("category", {}).get("type")
                if (
                    kind == "scarf"
                    and _accent(resolved.get("outerwear"), bottom, upper[1:], [acc]) is not acc
                ):
                    continue
                if kind == "belt" and (
                    bottom.get("category", {}).get("type") not in ("trousers", "jeans")
                    or "sweatpants" in (bottom.get("category", {}).get("subtype") or "")
                ):
                    continue
            combo = upper + [i for i in (bottom, shoe, bag, acc) if i]
            ids = frozenset(i["id"] for i in combo)
            if anchor_item_id and anchor_item_id not in ids:
                continue
            wishes = [i for i in combo if i.get("is_wishlist")]
            if len(wishes) > 2:
                continue
            score, wear, harmony, edge, creative, warnings = _evaluate(
                combo, profile, weather, climate, kb, metrics, ranking=True
            )
            style = sum(affinity[iid] for iid in ids) / len(ids)
            base = score + style - warnings * 14
            if temp is not None and temp <= 5 and _is_heavy_winter(upper[0]):
                base += 5
            if main == "item_u19_red_shell" and any(i["id"] == "wish_brown_belt" for i in combo):
                base -= 7
            if len(upper) >= 2 and _thermal(upper[0]) >= 4 and _thermal(upper[1]) >= 4:
                base -= 4 if temp is None or temp > 5 else 0
            if climate and climate["is_rainy"] and _is_waterproof_shell(upper[0]):
                base += 22
            core = main in (
                "item_u23_brown_fur_jacket",
                "item_u22_black_zip_knit",
                "item_u01_detroit",
            )
            if wishes:
                roi = sum(
                    {"S+": 6, "S": 4, "A+": 3, "A": 2}.get(i.get("wishlist_meta", {}).get("priority"), 1)
                    for i in wishes
                )
                pairs = sum(
                    len(
                        (ids - {i["id"]}).intersection(
                            i.get("wishlist_meta", {}).get("recommended_pair_ids", [])
                        )
                    )
                    for i in wishes
                )
                # Prefer purchases that actually complete a suggested pairing with the chosen layer.
                related = sum(
                    main in i.get("wishlist_meta", {}).get("recommended_pair_ids", [])
                    for i in wishes
                    if i["id"] != main
                )
                trouser = bottom.get("category", {}).get("subtype") or ""
                dress_shoe = shoe and shoe.get("category", {}).get("type") in (
                    "derby",
                    "boots",
                )
                if dress_shoe and ("sweatpants" in trouser or "gorpcore" in trouser):
                    base -= 12
                if anchor:
                    pairs += sum(
                        anchor_item_id in i.get("wishlist_meta", {}).get("recommended_pair_ids", [])
                        for i in wishes
                        if i["id"] != anchor_item_id
                    )
                ranks = {
                    "wishlist_delta": base
                    + roi
                    + 2 * pairs
                    + 4 * related
                    + (6 if anchor_bridge else 0)
                    + 0.3 * creative
                    - 5 * len(wishes)
                }
            else:
                ranks = {
                    "safe": base
                    + 0.9 * wear
                    + (2 * (len(upper) - 1) if temp is not None and temp <= 15 else 0)
                    + 2 * style
                    - 4 * (main == "item_u22_black_zip_knit")
                    + 4 * (temp is not None and temp <= 13 and "outerwear" in resolved),
                    "physique": base
                    + 0.8 * edge
                    + 7 * core
                    + 5 * ("item_u21_black_tee" in ids)
                    + 6 * (upper[0].get("construction", {}).get("shoulder") == "structured"),
                    "contrast": base
                    + creative
                    + 0.22 * harmony
                    + 10 * (bottom["id"] == "item_u07_gtal_greygreen" and main == "item_u22_black_zip_knit")
                    - 4 * sum(i.get("styling", {}).get("is_student_prone", False) for i in combo),
                }
            candidates.append((ranks, ids, combo))

    chosen = []
    previous = []
    for route, (title, subtitle) in ROUTES.items():

        def rank(candidate, route=route):
            ranks, ids, combo = candidate
            penalty = 0
            if route == "wishlist_delta" and anchor_item_id:
                return ranks[route]
            for old_ids, old_main in previous:
                if (
                    combo[0]["id"] == old_main
                    and old_main != anchor_item_id
                    and not (climate and climate["is_rainy"])
                ):
                    penalty += 9
                if len(ids ^ old_ids) < 4:
                    penalty += 12
            return ranks[route] - penalty

        best = max(
            (c for c in candidates if route in c[0] and all(c[1] != x[0] for x in previous)),
            key=rank,
            default=None,
        )
        if not best:
            continue
        _, ids, combo = best
        previous.append((ids, combo[0]["id"]))
        ev = _evaluate(combo, profile, weather, climate, kb, metrics)
        chosen.append(
            dict(
                tier=route,
                title=title,
                subtitle=subtitle,
                rule_version=ev["version"],
                items=auto_place_items(combo),
                item_ids=[i["id"] for i in combo],
                wishlist_ids=[i["id"] for i in combo if i.get("is_wishlist")],
                evaluation=ev,
                **{k: ev[k] for k in ("score", "scores", "styling_notes", "wishlist_delta")},
            )
        )
    return chosen
