"""In-memory public sandbox. No access to private JSON stores or user photos."""

import io
import re
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, FiniteFloat

import atlas
from collage_renderer import DATA, render_collage, swatch
from outfit_repair import attach_best, rank_repairs
from visual_critic import evaluate

router = APIRouter(prefix="/api/demo")
ASSETS = DATA / "wishlist_assets"
# Only these original illustrations may cross the public boundary.
CATALOG = {
    "wool_blouson": ("深灰羊毛短夹克", "outerwear", "#303237", "coarse"),
    "navy_zip_knit": ("藏青拉链开衫", "mid_layer", "#1D2940", "ribbed"),
    "black_mockneck": ("墨黑薄立领", "top", "#18191B", "fine"),
    "burgundy_mockneck": ("酒红薄立领", "top", "#532734", "fine"),
    "striped_collar_polo": ("冰蓝条纹 Polo", "top", "#ABC9D9", "smooth"),
    "iceblue_oxford": ("冰蓝牛津衬衫", "top", "#BDCFDF", "woven"),
    "caramel_knit": ("焦糖针织衫", "top", "#BC8252", "ribbed"),
    "ecru_jeans": ("本白直筒牛仔", "bottom", "#EDEADF", "coarse"),
    "charcoal_trousers": ("炭灰西裤", "bottom", "#45464B", "smooth"),
    "brown_derby": ("深棕德比鞋", "shoes", "#48332A", "smooth"),
    "brown_chelsea": ("棕色切尔西靴", "shoes", "#603F30", "smooth"),
}
SPECS = {
    "broad_athletic": (
        "宽肩健身型",
        183,
        82,
        "high",
        "倒三角 · 高对比",
        "正肩短夹克敞开，浅色领边接本白裤脚。",
        "wool_blouson black_mockneck ecru_jeans brown_derby striped_collar_polo",
    ),
    "slim_clean": (
        "清爽偏瘦型",
        172,
        60,
        "medium",
        "H 型 · 中对比",
        "细针织叠牛津纺，袖口露一指。",
        "navy_zip_knit black_mockneck charcoal_trousers brown_derby iceblue_oxford",
    ),
    "retro_stocky": (
        "复古厚实型",
        175,
        85,
        "low",
        "宽厚 · 暖调",
        "短外套留两条纵线，焦糖棕呼应皮靴。",
        "wool_blouson burgundy_mockneck ecru_jeans brown_chelsea caramel_knit",
    ),
}


def _item(key):
    name, role, color, texture = CATALOG[key]
    asset = "/api/demo/assets/" + key + "/"
    cut = {"fit": "relaxed" if role == "outerwear" else "regular"}
    if role == "outerwear":
        cut.update(garment_length="cropped", shoulder="structured")
    if role == "bottom":
        cut.update(leg_shape="straight", waist_rise="high")
    if key.endswith("mockneck"):
        cut.update(neckline="mockneck")
    return {
        "id": "demo_" + key,
        "name": name,
        "category": {"group": "top" if role == "mid_layer" else role, "type": key},
        "styling": {
            "layer_role": role,
            "formality": 0.55,
            "styles": ["clean_relaxed"],
            "occasions": ["daily"],
        },
        "construction": cut,
        "appearance": {
            "palette": [swatch(color)],
            "pattern": "striped" if "striped" in key else "solid",
        },
        "inventory": {"status": "available"},
        "fabric": {"texture": texture, "sheen": "matte", "structure": 0.6},
        "assets": {"cutout": asset + "cutout.png", "thumbnail": asset + "thumb.png"},
    }


def _spec(aid):
    if aid not in SPECS:
        raise HTTPException(404, "未找到公开原型")
    return SPECS[aid]


def _profile(aid):
    label, h, w, contrast, tag, summary, _keys = _spec(aid)
    return {
        "archetype_id": aid,
        "label": label,
        "height_cm": h,
        "weight_kg": w,
        "contrast": contrast,
        "tagline": tag,
        "summary": summary,
    }


def _pool(aid):
    return [_item(k) for k in _spec(aid)[-1].split()]


def _id(aid, indices, temp, rain, wind):
    return f"demo_{atlas.TYPES.index(aid)}_{''.join(map(str, indices))}_{temp}_{int(rain)}{int(wind)}"


@lru_cache(maxsize=128)
def _review(aid, indices, temp=None, rain=False, wind=False):
    pool = _pool(aid)
    weather = {"temp_c": temp, "is_rainy": rain, "is_windy": wind}

    def score(items):
        result = evaluate(items, _profile(aid), weather, public=True)
        indices_by_id = {p["id"]: n for n, p in enumerate(pool)}
        keys = [indices_by_id[i["id"]] for i in items]
        cid = _id(aid, keys, temp, rain, wind)
        result.update(critique_id=cid, collage_url=f"/api/demo/collages/{cid}.jpg")
        # The public sandbox never loads the private knowledge snapshot.
        result["legacy_scores"] = {}
        return result

    before = score([pool[i] for i in indices])
    attach_best(before, rank_repairs(before, pool, score))
    return before


def lookup(cid):
    match = re.fullmatch(
        r"demo_([012])_([0-5]{1,6})_(None|-?[0-9]{1,2})_([01])([01])", cid
    )
    if not match:
        raise HTTPException(404, "无此公开验收单")
    index, selection, temp, rain, wind = match.groups()
    aid = atlas.TYPES[int(index)]
    indices = tuple(map(int, selection))
    if max(indices) >= len(_spec(aid)[-1].split()) or len(set(indices)) != len(indices):
        raise HTTPException(404, "无此公开组合")
    if cid == FEATURED[aid]["featured_critique"]["critique_id"]:
        return FEATURED[aid]["featured_critique"]
    return _review(
        aid, indices, None if temp == "None" else int(temp), rain == "1", wind == "1"
    )


def _featured(aid):
    profile = _profile(aid)
    pool = _pool(aid)
    result = dict(_review(aid, tuple(range(len(pool) - 1))), mode="demo_precomputed")
    after = result["after"]
    names = ["肩腰转折", "领边留白", "鞋裤衔接"]
    tips = [
        profile["summary"],
        "深领旁留一指浅色，门襟打开成 V。",
        "直筒裤口轻落鞋面，走动时不盖住鞋头。",
    ]
    looks = [
        {
            "look_id": aid + "_before",
            "title": "原始搭配",
            "item_ids": result["item_ids"],
            "placements": result["placements"],
        }
    ]
    if after:
        looks.append(
            {
                "look_id": aid + "_after",
                "title": "专家改后",
                "item_ids": after["item_ids"],
                "placements": after["placements"],
            }
        )
    return dict(
        **profile,
        profile=profile,
        items=pool,
        looks=looks,
        featured_critique=result,
        palette=[i["appearance"]["palette"][0] for i in (pool[0], pool[-1], pool[-3])],
        style_cards=[{"title": name, "desc": tip} for name, tip in zip(names, tips)],
    )


FEATURED = {aid: _featured(aid) for aid in SPECS}


@router.get("/archetypes")
def archetypes():
    return {"archetypes": list(FEATURED.values())}


@router.get("/archetypes/{archetype_id}")
def archetype(archetype_id: str):
    _spec(archetype_id)
    return FEATURED[archetype_id]


class Onboarding(BaseModel):
    build: Literal["inverted", "h_slim", "o_stocky"]
    height_cm: FiniteFloat = Field(gt=0, le=300)
    weight_kg: FiniteFloat = Field(gt=0, le=500)
    contrast: Literal["high", "medium", "low"]
    styles: list[str] = Field(default_factory=list, max_length=12)


@router.post("/onboarding")
def onboarding(req: Onboarding):
    aid = atlas.TYPES[("inverted", "h_slim", "o_stocky").index(req.build)]
    data = FEATURED[aid]
    featured = data["featured_critique"]
    refs = featured["references"]
    color = {"high": "浅领配深外层", "medium": "冰蓝接中灰", "low": "燕麦与浅灰渐变"}[
        req.contrast
    ]
    focus = "直筒裤脚轻贴鞋面" if req.height_cm >= 176 else "短上衣露出腰头"
    direction = (
        "复古" if any(v in ("retro", "复古", "vintage") for v in req.styles) else "日常"
    )
    return {
        "archetype_id": aid,
        "style_title": direction + " · " + data["tagline"],
        "subtitle": data["summary"],
        "palette": data["palette"],
        "formulas": [data["summary"], color + "，" + focus],
        "dos": [color, focus],
        "donts": ["避免两圈厚领相叠", "避免裤口在鞋面堆成多道横褶"],
        "reference_diagram_url": refs[0]["image"] if refs else None,
        "featured_critique": featured,
    }


class Weather(BaseModel):
    temp_c: FiniteFloat | None = Field(None, ge=-90, le=90)
    feels_like_c: FiniteFloat | None = Field(None, ge=-90, le=90)
    wind_kmh: FiniteFloat = 0
    is_rainy: bool = False
    is_windy: bool = False


class Selection(BaseModel):
    archetype_id: str
    item_ids: list[str] = Field(default_factory=list, max_length=6)
    weather: Weather | None = None


@router.post("/critique")
def critique(req: Selection):
    data = archetype(req.archetype_id)
    ids = req.item_ids or data["looks"][0]["item_ids"]
    index = {i["id"]: n for n, i in enumerate(data["items"])}
    if not set(ids) <= index.keys() or len(ids) != len(set(ids)):
        raise HTTPException(422, "仅支持该原型的公开单品，不可重复")
    w = req.weather or Weather()
    temp = w.feels_like_c if w.feels_like_c is not None else w.temp_c
    return lookup(
        _id(
            req.archetype_id,
            [index[i] for i in ids],
            None if temp is None else round(temp),
            w.is_rainy,
            w.is_windy or w.wind_kmh >= 24,
        )
    )


@router.get("/assets/{key}/{name}")
def asset(key: str, name: str):
    if key not in CATALOG or name not in ("cutout.png", "thumb.png"):
        raise HTTPException(404)
    path = ASSETS / ("wish_" + key) / name
    if not path.is_file() or not path.resolve().is_relative_to(ASSETS.resolve()):
        raise HTTPException(404)
    return FileResponse(path)


@lru_cache(maxsize=16)
def _collage(ids):
    items = []
    for iid in ids:
        key = iid.removeprefix("demo_")
        item = _item(key)
        item["assets"] = {"cutout": f"/wishlist-media/wish_{key}/cutout.png"}
        items.append(item)
    im = render_collage(items, roots={"/wishlist-media/": ASSETS}, display=True)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return buf.getvalue()


@router.get("/collages/{cid}.jpg")
def collage(cid: str):
    return Response(_collage(tuple(lookup(cid)["item_ids"])), media_type="image/jpeg")
