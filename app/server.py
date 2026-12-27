"""Style Commander Local Studio Web App (FastAPI + Weather + Biometric Profile + Fashion-Director)."""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import math
import mimetypes
import re
import secrets
import socket
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from threading import Lock, RLock
from typing import Any, Literal

import httpx
import uvicorn
from fastapi import BackgroundTasks, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

import atlas
import daily
import demo
import guard
import llm_gateway as gateway
import visual_critic
from collage_renderer import render_collage
from image_ops import has_rembg, process_uploaded_garment
from outfit_repair import attach_best, rank_repairs
from rule_engine import (
    PROJECT_ROOT,
    analyze_personal_profile,
    auto_place_items,
    classify_weather_tier,
    evaluate_outfit,
    load_active_knowledge,
    recommend_outfits,
)

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"
DATA_DIR = PROJECT_ROOT / "data"
ITEMS_MEDIA_DIR = DATA_DIR / "items"
PERSONAL_DIR = PROJECT_ROOT / "personal"
PERSONAL_PHOTOS_DIR = PERSONAL_DIR / "photos"

WARDROBE_FILE = DATA_DIR / "wardrobe.json"
WISHLIST_FILE = DATA_DIR / "wishlist.json"
WISHLIST_MEDIA_DIR = DATA_DIR / "wishlist_assets"
WISHLIST_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
OUTFITS_FILE = DATA_DIR / "outfits.json"
SETTINGS_FILE = DATA_DIR / "settings.local.json"
WEATHER_CACHE_FILE = DATA_DIR / "weather_cache.json"
PROFILE_FILE = PERSONAL_DIR / "profile.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
ITEMS_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

DAILY_FILE = DATA_DIR / "daily_events.json"
CRITIC_HISTORY_FILE = DATA_DIR / "critic_history.json"
CRITIC_RENDERS_DIR = DATA_DIR / "critic_renders"
MUSE_DIR = PROJECT_ROOT / "exports/muse-pack"
_muse_lock = Lock()
app = FastAPI(title="Fitforge", version="2.0.0")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/media", StaticFiles(directory=str(ITEMS_MEDIA_DIR)), name="media")
app.mount(
    "/wishlist-media",
    StaticFiles(directory=str(WISHLIST_MEDIA_DIR)),
    name="wishlist-media",
)


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def _now_iso() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def _default_profile() -> dict[str, Any]:
    return {
        "schema_version": "1.1",
        "city": "南通",
        "height_cm": None,
        "weight_kg": None,
        "shoulder_cm": None,
        "chest_cm": None,
        "waist_cm": None,
        "hip_cm": None,
        "inseam_cm": None,
        "shoulder_type": "balanced",  # narrow_sloped | balanced | broad
        "torso_leg_ratio": "balanced",  # short_legs | balanced | long_legs
        "thigh_build": "average",  # slim | average | muscular
        "belly_note": "flat",  # flat | slight
        "body_notes": "",
        "skin_tone": "medium",  # fair | medium | tan
        "undertone": "neutral",  # cool | neutral | warm
        "contrast": "medium",  # low | medium | high
        "face_lines": "balanced",  # sharp | balanced | soft
        "facial_weight": "medium",  # light | medium | strong
        "glasses_hair": "",
        "preferred_direction": "clean_relaxed",
        "three_words": {
            "practical": "简洁",
            "aspirational": "利落有质感",
            "emotional": "松弛",
        },
        "preferred_near_face_colors": ["纯白", "浅灰", "米白", "炭灰"],
        "avoid_near_face_colors": [],
        "dislikes": ["紧身小脚裤"],
        "reference_garments": {
            "favorite_top": "",
            "favorite_bottom": "",
            "favorite_outerwear": "",
        },
        "photos": {
            "full_body": None,
            "face_portrait": None,
        },
        "updated_at": None,
    }


_store_lock = RLock()


def _locked(func):
    @wraps(func)
    def guarded(*args, **kwargs):
        with _store_lock:
            return func(*args, **kwargs)

    return guarded


def _records(path: Path) -> list[dict[str, Any]]:
    with _store_lock:
        data = _read_json(path, None) if path.exists() else []
        if not isinstance(data, list):
            raise HTTPException(500, f"{path.name} 数据异常，已暂停读写")
        return data


def _load_wardrobe() -> list[dict[str, Any]]:
    return _records(WARDROBE_FILE)


def _load_wishlist() -> list[dict[str, Any]]:
    return _records(WISHLIST_FILE)


@_locked
def _select_items(ids: list[str]) -> list[dict[str, Any]]:
    lookup = {i["id"]: i for i in _load_wardrobe() + _load_wishlist()}
    return [lookup[iid] for iid in dict.fromkeys(ids) if iid in lookup]


def _save_wardrobe(items: list[dict[str, Any]]) -> None:
    _write_json(WARDROBE_FILE, items)


def _load_outfits() -> list[dict[str, Any]]:
    return _records(OUTFITS_FILE)


def _save_outfits(outfits: list[dict[str, Any]]) -> None:
    _write_json(OUTFITS_FILE, outfits)


WMO_ZH = {
    0: "晴朗",
    1: "大部晴朗",
    2: "多云",
    3: "阴天",
    45: "有雾",
    48: "冻雾",
    51: "毛毛雨",
    53: "小雨",
    55: "中毛毛雨",
    61: "小雨",
    63: "中雨",
    65: "大雨",
    71: "小雪",
    73: "中雪",
    75: "大雪",
    80: "阵雨",
    81: "中阵雨",
    82: "强阵雨",
    95: "雷阵雨",
}


async def _fetch_open_meteo(city: str, *, private=True) -> dict[str, Any]:
    cache = _read_json(WEATHER_CACHE_FILE, {}) if private else {}
    key = city.strip().lower()
    cached = cache.get(key)
    if cached and (time.time() - float(cached.get("fetched_at", 0)) < 3600):
        return cached["data"]

    async with httpx.AsyncClient(timeout=12.0) as client:
        geo = await client.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={
                "name": city.strip(),
                "count": 1,
                "language": "zh",
                "format": "json",
            },
        )
        geo.raise_for_status()
        results = geo.json().get("results") or []
        if not results:
            raise HTTPException(
                status_code=404,
                detail=f"未找到城市「{city}」，请尝试标准城市名。",
            )
        loc = results[0]
        lat, lon = loc["latitude"], loc["longitude"]
        display_city = loc.get("name") or city

        fc = await client.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 1,
            },
        )
        fc.raise_for_status()
        j = fc.json()

    cur = j.get("current") or {}
    daily = j.get("daily") or {}
    wcode = int(cur.get("weather_code", 0))
    precip = float(cur.get("precipitation") or 0)
    rain_prob = int((daily.get("precipitation_probability_max") or [0])[0] or 0)
    is_rainy = (
        precip > 0.1
        or wcode in (51, 53, 55, 61, 63, 65, 80, 81, 82, 95)
        or rain_prob >= 55
    )
    wind_kmh = float(cur.get("wind_speed_10m") or 0)

    data = {
        "city": display_city,
        "temp_c": round(float(cur.get("temperature_2m", 12)), 1),
        "feels_like_c": round(
            float(cur.get("apparent_temperature", cur.get("temperature_2m", 12))), 1
        ),
        "temp_min_c": round(float((daily.get("temperature_2m_min") or [0])[0]), 1),
        "temp_max_c": round(float((daily.get("temperature_2m_max") or [0])[0]), 1),
        "rain_prob": rain_prob,
        "wind_kmh": round(wind_kmh, 1),
        "weather_code": wcode,
        "condition_zh": WMO_ZH.get(wcode, "多云"),
        "is_rainy": is_rainy,
        "is_windy": wind_kmh >= 24,
        "updated_at": _now_iso(),
    }
    data["tier_info"] = classify_weather_tier(data)
    cache[key] = {"fetched_at": time.time(), "data": data}
    if private:
        with _store_lock:
            _write_json(WEATHER_CACHE_FILE, cache)
    return data


PORT = 8765
DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


def lan_ips():
    candidates = []
    try:
        # UDP connect selects the default local interface without sending any packets.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            candidates.append(sock.getsockname()[0])
    except OSError:
        pass
    try:
        candidates.extend(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return [
        ip
        for ip in dict.fromkeys(candidates)
        if ip.startswith(("10.", "192.168."))
        or ip.startswith("172.")
        and 16 <= int(ip.split(".")[1]) <= 31
    ] or ["127.0.0.1"]


@_locked
def _load_settings():
    if not SETTINGS_FILE.exists():
        return gateway.normalize_settings({})
    try:
        raw = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))
        settings = gateway.normalize_settings(raw)
        if any(k in raw for k in ("vlm_base_url", "vlm_model", "vlm_api_key")):
            _write_json(SETTINGS_FILE, settings)
        return settings
    except (ValueError, OSError, TypeError, AttributeError) as exc:
        raise HTTPException(
            503, "模型设置文件不可用，请检查 settings.local.json"
        ) from exc


@app.middleware("http")
async def external_auth(request: Request, call_next):
    if request.url.path.startswith("/api/v1/"):
        try:
            token = _load_settings()["external_api_key"]
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        scheme, _, credential = request.headers.get("authorization", "").partition(" ")
        if token and (
            scheme.lower() != "bearer"
            or not secrets.compare_digest(credential.encode(), token.encode())
        ):
            return JSONResponse(
                {"detail": "外部 API 需要有效的 Bearer Token"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https?://(?:localhost|127\.0\.0\.1|\[::1\]|(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))(?:\.\d{1,3}){2})(?::(?:5173|8765))?",
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


# Register last so the privacy boundary also covers preflight and legacy mounts.
app.middleware("http")(guard.enforce)
app.include_router(guard.router)
app.include_router(demo.router)
app.include_router(daily.build_router(sys.modules[__name__]))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's normal validation body includes the rejected input, which may contain keys.
    if request.url.path in {
        "/api/owner/unlock",
        "/api/critic/review",
        "/api/critic/fix",
        "/api/critic/references",
    }:
        return JSONResponse({"detail": "请检查请求字段和格式"}, status_code=422)
    if request.url.path in {
        "/api/llm/config",
        "/api/llm/test",
        "/api/settings",
    }:
        return JSONResponse({"detail": "请检查模型配置字段和请求格式"}, status_code=422)
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(gateway.GatewayError)
async def gateway_error(request: Request, exc: gateway.GatewayError):
    return JSONResponse({"detail": str(exc)}, status_code=502)


def _frontend_dir():
    return DIST_DIR if (DIST_DIR / "index.html").is_file() else STATIC_DIR


if (DIST_DIR / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST_DIR / "assets"), name="assets")
else:
    # A first build may complete while the backend is already running.
    @app.get("/assets/{asset:path}", include_in_schema=False)
    async def serve_asset(asset: str, request: Request):
        if not (DIST_DIR / "assets").is_dir():
            raise HTTPException(404, "尚未构建前端")
        return await StaticFiles(directory=DIST_DIR / "assets").get_response(
            asset, request.scope
        )


@app.get("/manifest.webmanifest", include_in_schema=False)
@app.get("/sw.js", include_in_schema=False)
@app.get("/icon-192.png", include_in_schema=False)
@app.get("/icon-512.png", include_in_schema=False)
@app.get("/favicon.svg", include_in_schema=False)
def serve_pwa(request: Request):
    path = _frontend_dir() / request.url.path.lstrip("/")
    if not path.is_file():
        raise HTTPException(404, "缺少 PWA 资源")
    media = {
        ".webmanifest": "application/manifest+json",
        ".js": "text/javascript",
        ".svg": "image/svg+xml",
    }
    return FileResponse(
        path, media_type=media.get(path.suffix), headers={"Cache-Control": "no-cache"}
    )


@app.get("/", include_in_schema=False)
@app.get("/m", include_in_schema=False)
@app.get("/m/r/{rest:path}", include_in_schema=False)
@app.get("/m/{rest:path}", include_in_schema=False)
@app.get("/studio", include_in_schema=False)
@app.get("/wardrobe", include_in_schema=False)
@app.get("/wishlist", include_in_schema=False)
@app.get("/profile", include_in_schema=False)
@app.get("/ai", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(
        _frontend_dir() / "index.html", headers={"Cache-Control": "no-cache"}
    )


@app.get("/api/health")
def health(request: Request) -> dict[str, Any]:
    if not request.state.owner:
        return {"ok": True, "version": "2.0.0", "app_name": "Fitforge"}
    kb = load_active_knowledge()
    settings = _load_settings()
    return {
        "ok": True,
        "project_root": str(PROJECT_ROOT),
        "wardrobe_file": str(WARDROBE_FILE),
        "profile_file": str(PROFILE_FILE),
        "rembg_installed": has_rembg(),
        "knowledge_version": kb["active_version"],
        "rules_count": len(kb["rules"]),
        "wishlist_count": len(_load_wishlist()),
        "wardrobe_count": len(_load_wardrobe()),
        "lan_urls": [f"http://{ip}:{PORT}" for ip in lan_ips()],
        "frontend_mode": "vue_dist" if _frontend_dir() == DIST_DIR else "legacy_static",
        "llm_ready": {
            slot: gateway.slot_ready(slot, settings[slot]) for slot in gateway.SLOTS
        },
    }


@app.get("/api/llm/providers")
def providers():
    presets = []
    for pid, p in gateway.PROVIDER_PRESETS.items():
        slots = ["chat"]
        if p["supports_vision"]:
            slots.append("vision")
        if pid == "custom":
            slots.append("tryon")
        presets.append(
            dict(id=pid, **p, slots=slots, models=p["chat_models"] + p["vision_models"])
        )
    return {
        "providers": {p["id"]: p for p in presets},
        "presets": presets,
        "config": gateway.public_config(_load_settings()),
    }


@app.get("/api/llm/config")
def get_llm_config():
    return {"config": gateway.public_config(_load_settings())}


@app.put("/api/llm/config")
@_locked
def put_llm_config(payload: dict[str, Any]):
    try:
        settings = gateway.update_settings(_load_settings(), payload)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            422, "模型配置无效，请检查服务商、接口地址、模型和请求头"
        ) from exc
    _write_json(SETTINGS_FILE, settings)
    return {"ok": True, "config": gateway.public_config(settings)}


class TestSlotReq(BaseModel):
    slot: Literal["chat", "vision", "tryon"]
    override: dict[str, Any] | None = None


@app.post("/api/llm/test")
async def test_llm(req: TestSlotReq):
    return await gateway.test_provider_slot(req.slot, _load_settings(), req.override)


class WeatherRequest(BaseModel):
    weather: dict[str, Any] | None = None

    @field_validator("weather")
    @classmethod
    def validate_weather(cls, weather):
        for key in ("temp_c", "feels_like_c", "wind_kmh"):
            if weather and weather.get(key) is not None:
                try:
                    number = float(weather[key])
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(f"{key} 必须为数字") from exc
                if not math.isfinite(number):
                    raise ValueError(f"{key} 必须为有限数字")
        return weather


class ChatReq(WeatherRequest):
    message: str = Field(min_length=1, max_length=12000)
    history: list[dict[str, Any]] = Field(default_factory=list)
    canvas_item_ids: list[str] | None = None
    include_wishlist: bool = True
    style_hint: str | None = None


@_locked
def _context_data():
    return (
        _load_wardrobe(),
        _load_wishlist(),
        {**_default_profile(), **_read_json(PROFILE_FILE, {})},
        load_active_knowledge(),
    )


@app.post("/api/v1/chat")
@app.post("/api/llm/stylist-chat")
async def stylist_chat(req: ChatReq):
    wardrobe, wishlist, profile, kb = _context_data()
    return await gateway.stylist_chat(
        **req.model_dump(),
        wardrobe=wardrobe,
        wishlist=wishlist,
        profile=profile,
        kb=kb,
        settings=_load_settings(),
    )


@app.get("/api/v1/context")
def external_context():
    return gateway.build_context(*_context_data())


@app.get("/api/v1/wardrobe")
def external_wardrobe():
    rows = gateway.compact_items(_load_wardrobe())
    return {"items": rows, "count": len(rows)}


@app.get("/api/v1/wishlist")
def external_wishlist():
    rows = gateway.compact_items(_load_wishlist())
    return {"items": rows, "count": len(rows)}


@app.get("/api/v1/openapi-guide")
def guide():
    return {
        **gateway.build_openapi_guide(lan_ips()[0], PORT),
        "token_enabled": bool(_load_settings()["external_api_key"]),
    }


@app.get("/api/weather")
async def get_weather(request: Request, city: str | None = None) -> dict[str, Any]:
    city = city or ("南通" if request.state.owner else "上海")
    try:
        return await _fetch_open_meteo(city, private=request.state.owner)
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise HTTPException(
            status_code=502, detail="实时天气获取失败，可手动填写温度勾选降雨"
        ) from exc


@app.get("/api/knowledge")
def get_knowledge() -> dict[str, Any]:
    kb = load_active_knowledge()
    return {
        "active_version": kb["active_version"],
        "previous_version": kb["previous_version"],
        "updated_at": kb["updated_at"],
        "domains": kb["domains"],
        "rules": kb["rules"],
    }


@app.get("/api/items")
def list_items() -> dict[str, Any]:
    items = _load_wardrobe()
    return {"items": items, "count": len(items), "wardrobe_path": str(WARDROBE_FILE)}


@app.get("/api/wishlist")
def list_wishlist() -> dict[str, Any]:
    items = _load_wishlist()
    return {"items": items, "count": len(items), "wishlist_path": str(WISHLIST_FILE)}


@app.post("/api/wishlist/{item_id}/promote")
@_locked
def promote_item(item_id: str) -> dict[str, Any]:
    wishes = _load_wishlist()
    wardrobe = _load_wardrobe()
    item = next((i for i in wishes if i["id"] == item_id), None)
    if item is None:
        raise HTTPException(404, "待购单品不存在或已入橱")
    if any(i["id"] == item_id for i in wardrobe):
        raise HTTPException(409, "衣橱中已存在相同编号")
    item["is_wishlist"] = False
    item["inventory"]["status"] = "available"
    item["provenance"]["updated_at"] = _now_iso()
    remaining = [i for i in wishes if i["id"] != item_id]
    # Preserve IDs and media paths so saved canvases keep working after promotion.
    _save_wardrobe([item, *wardrobe])
    try:
        _write_json(WISHLIST_FILE, remaining)
    except OSError:
        _save_wardrobe(wardrobe)
        raise
    return {
        "promoted": item,
        "wardrobe_count": len(wardrobe) + 1,
        "wishlist_count": len(remaining),
    }


@app.post("/api/items/upload")
async def upload_items(
    background_tasks: BackgroundTasks,
    files: list[UploadFile],
    auto_tag_with_vlm: bool = Form(False),
    group: str = Form("top"),
    layer_role: str = Form("top"),
    fit: str = Form("regular"),
    cutout_mode: str = Form("auto"),
) -> dict[str, Any]:
    created: list[dict[str, Any]] = []
    for uf in files:
        raw = await uf.read()
        if not raw:
            continue
        item_id = f"item_{uuid.uuid4().hex[:8]}"
        item_dir = ITEMS_MEDIA_DIR / item_id
        try:
            info = await run_in_threadpool(
                process_uploaded_garment, raw, item_dir, cutout_mode=cutout_mode
            )
        except (
            Image.DecompressionBombError,
            Image.UnidentifiedImageError,
            ValueError,
        ) as exc:
            raise HTTPException(422, "无法处理该图片，请检查格式和分辨率") from exc
        palette = info["palette"]
        primary_name = palette[0]["name"] if palette else ""
        group_zh = {
            "top": "上衣",
            "outerwear": "外套",
            "bottom": "裤装",
            "one_piece": "连体/套装",
            "shoes": "鞋履",
            "bag": "包袋",
            "accessory": "配饰",
        }.get(group, "单品")
        record = {
            "schema_version": "1.0.0",
            "id": item_id,
            "name": f"{primary_name}{group_zh}"
            if primary_name
            else Path(uf.filename or "新单品").stem,
            "category": {"group": group, "type": group, "subtype": None},
            "construction": {
                "fit": fit,
                "shoulder": None,
                "neckline": None,
                "garment_length": None,
                "waist_rise": "mid" if group == "bottom" else None,
                "leg_shape": "straight" if group == "bottom" else None,
                "hem_shape": "straight",
            },
            "fabric": {
                "visual_material": [],
                "fiber_composition": None,
                "texture": "fine",
                "sheen": "matte",
                "structure": 0.55
                if group in ("outerwear", "bottom", "shoes")
                else 0.45,
            },
            "appearance": {
                "pattern": "solid",
                "palette": palette,
                "color_source": "masked_image",
                "color_space": "CIELAB_D65",
            },
            "styling": {
                "layer_role": layer_role or group,
                "styles": ["clean_relaxed"],
                "occasions": ["daily"],
                "seasons": ["spring", "autumn"],
                "formality": 0.4,
            },
            "personal_fit": {"size_label": "", "notes": ""},
            "assets": {
                "original": f"/media/{item_id}/{info['files']['original']}",
                "cutout": f"/media/{item_id}/{info['files']['cutout']}",
                "thumbnail": f"/media/{item_id}/{info['files']['thumbnail']}",
                "local_dir": str(item_dir),
                "cutout_mode": info["cutout_mode"],
            },
            "inventory": {
                "status": "available",
                "wear_count": 0,
                "last_worn_at": None,
                "favorite": False,
            },
            "provenance": {
                "sha": info["sha"],
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
                "needs_review": True,
                "user_locked_fields": [],
            },
        }
        created.append(record)
    with _store_lock:
        _save_wardrobe([*reversed(created), *_load_wardrobe()])
    if auto_tag_with_vlm:
        try:
            settings = _load_settings()
        except HTTPException:
            settings = None
        if settings and gateway.slot_ready("vision", settings["vision"]):
            for item in created:
                background_tasks.add_task(_auto_tag, item["id"], settings)
    return {"created": created, "count": len(created)}


@app.patch("/api/items/{item_id}")
@_locked
def update_item(item_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    wardrobe = _load_wardrobe()
    for idx, item in enumerate(wardrobe):
        if item["id"] == item_id:
            for key in (
                "name",
                "category",
                "construction",
                "fabric",
                "appearance",
                "styling",
                "personal_fit",
                "inventory",
            ):
                if key in patch:
                    if isinstance(patch[key], dict) and isinstance(item.get(key), dict):
                        item[key].update(patch[key])
                    else:
                        item[key] = patch[key]
            item.setdefault("provenance", {})["updated_at"] = _now_iso()
            item["provenance"]["needs_review"] = False
            wardrobe[idx] = item
            _save_wardrobe(wardrobe)
            return {"item": item}
    raise HTTPException(status_code=404, detail="未找到该衣物")


@app.post("/api/items/{item_id}/recut")
@_locked
def recut_item(item_id: str, mode: str = "border") -> dict[str, Any]:
    wardrobe = _load_wardrobe()
    for idx, item in enumerate(wardrobe):
        if item["id"] == item_id:
            item_dir = ITEMS_MEDIA_DIR / item_id
            orig = item_dir / "original.jpg"
            if not orig.exists():
                raise HTTPException(status_code=404, detail="原图不存在")
            info = process_uploaded_garment(
                orig.read_bytes(), item_dir, cutout_mode=mode
            )
            if "appearance.palette" not in item["provenance"].get(
                "user_locked_fields", []
            ):
                item["appearance"]["palette"] = info["palette"]
            item["assets"]["cutout_mode"] = info["cutout_mode"]
            item["provenance"]["updated_at"] = _now_iso()
            wardrobe[idx] = item
            _save_wardrobe(wardrobe)
            return {"item": item}
    raise HTTPException(status_code=404, detail="未找到该衣物")


@app.post("/api/llm/analyze-garment/{item_id}")
@app.post("/api/items/{item_id}/analyze")
async def analyze_item_vlm(item_id: str) -> dict[str, Any]:
    if not any(i["id"] == item_id for i in _load_wardrobe()):
        raise HTTPException(404, "未找到该衣物")
    orig = ITEMS_MEDIA_DIR / item_id / "original.jpg"
    if not orig.is_file():
        raise HTTPException(404, "原图不存在")
    settings = _load_settings()
    if not gateway.slot_ready("vision", settings["vision"]):
        raise HTTPException(400, "请先配置支持识图的视觉模型")
    parsed = await gateway.analyze_garment_with_vlm(orig, settings)
    return _apply_analysis(item_id, parsed, settings["vision"]["model"])


async def _auto_tag(item_id, settings):
    try:
        parsed = await gateway.analyze_garment_with_vlm(
            ITEMS_MEDIA_DIR / item_id / "original.jpg", settings
        )
        _apply_analysis(item_id, parsed, settings["vision"]["model"], automatic=True)
    except Exception as exc:  # noqa: BLE001 - background inference must never fail an upload
        logging.getLogger(__name__).warning(
            "Auto-tag failed for %s (%s)", item_id, type(exc).__name__
        )


@_locked
def _apply_analysis(item_id, parsed, model, automatic=False):
    wardrobe = _load_wardrobe()
    for item in wardrobe:
        if item["id"] == item_id:
            provenance = item.setdefault("provenance", {})
            if automatic and not provenance.get("needs_review"):
                return {"item": item}
            locked = provenance.get("user_locked_fields", [])
            if parsed.get("name") and "name" not in locked:
                item["name"] = parsed["name"]
            for sec in ("category", "construction", "fabric", "styling"):
                if sec not in locked:
                    item.setdefault(sec, {}).update(
                        {
                            k: v
                            for k, v in parsed.get(sec, {}).items()
                            if v is not None and f"{sec}.{k}" not in locked
                        }
                    )
            provenance.update(model=model, updated_at=_now_iso(), needs_review=False)
            _save_wardrobe(wardrobe)
            return {"item": item}
    raise HTTPException(status_code=404, detail="未找到该衣物")


@app.delete("/api/items/{item_id}")
@_locked
def delete_item(item_id: str) -> dict[str, Any]:
    wardrobe = _load_wardrobe()
    next_w = [i for i in wardrobe if i["id"] != item_id]
    if len(next_w) == len(wardrobe):
        raise HTTPException(status_code=404, detail="未找到该衣物")
    _save_wardrobe(next_w)
    return {"deleted": item_id, "remaining": len(next_w)}


class EvaluateReq(WeatherRequest):
    item_ids: list[str]


@app.post("/api/v1/evaluate")
@app.post("/api/outfits/evaluate")
def api_evaluate_outfit(req: EvaluateReq) -> dict[str, Any]:
    selected = _select_items(req.item_ids)
    profile = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    return evaluate_outfit(selected, profile=profile, weather=req.weather)


class RecommendReq(WeatherRequest):
    include_wishlist: bool = True
    need_bag: bool = False
    occasion: str = "daily"
    target_style: str = "clean_relaxed"
    anchor_item_id: str | None = None


@app.post("/api/v1/recommend")
@app.post("/api/outfits/recommend")
def api_recommend_outfits(req: RecommendReq) -> dict[str, Any]:
    with _store_lock:
        wardrobe = _load_wardrobe()
        wishlist = _load_wishlist() if req.include_wishlist else []
    profile = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    recs = recommend_outfits(
        wardrobe,
        occasion=req.occasion,
        target_style=req.target_style,
        anchor_item_id=req.anchor_item_id,
        include_wishlist=req.include_wishlist,
        wishlist=wishlist,
        need_bag=req.need_bag,
        profile=profile,
        weather=req.weather,
    )
    return {"recommendations": recs, "count": len(recs)}


@app.post("/api/outfits/auto-layout")
def api_auto_layout(req: EvaluateReq) -> dict[str, Any]:
    selected = _select_items(req.item_ids)
    return {"items": auto_place_items(selected)}


@app.get("/api/outfits")
def list_outfits() -> dict[str, Any]:
    return {"outfits": _load_outfits()}


@app.post("/api/outfits")
@_locked
def save_outfit(payload: dict[str, Any]) -> dict[str, Any]:
    outfits = _load_outfits()
    prior = next((o for o in outfits if o["id"] == payload.get("id")), {})
    outfit = {
        **prior,
        "id": payload.get("id") or f"outfit_{uuid.uuid4().hex[:8]}",
        "title": payload.get("title") or "未命名搭配",
        "occasion": payload.get("occasion") or "daily",
        "canvas": payload.get("canvas")
        or {"aspect_ratio": "3:4", "background": "#F4F1EA"},
        "items": payload.get("items") or [],
        "rule_version": load_active_knowledge()["active_version"],
        "feedback": payload.get("feedback", prior.get("feedback", "")),
        "created_at": prior.get("created_at") or _now_iso(),
    }
    outfits = [o for o in outfits if o["id"] != outfit["id"]]
    outfits.insert(0, outfit)
    _save_outfits(outfits)
    return {"outfit": outfit}


@app.post("/api/outfits/{outfit_id}/feedback")
@_locked
def record_feedback(outfit_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    outfits = _load_outfits()
    outfit = next((o for o in outfits if o["id"] == outfit_id), None)
    if outfit is None:
        raise HTTPException(404, "搭配不存在")
    feedback = payload["feedback"] if set(payload) == {"feedback"} else payload
    if not feedback or (isinstance(feedback, str) and not feedback.strip()):
        raise HTTPException(422, "请填写试穿反馈")
    outfit["feedback"] = feedback
    outfit.setdefault("feedback_history", []).append(
        {"feedback": feedback, "created_at": _now_iso()}
    )
    _save_outfits(outfits)
    return {"ok": True, "outfit": outfit, "feedback": feedback}


@app.delete("/api/outfits/{outfit_id}")
@_locked
def delete_outfit(outfit_id: str) -> dict[str, Any]:
    outfits = [o for o in _load_outfits() if o["id"] != outfit_id]
    _save_outfits(outfits)
    return {"deleted": outfit_id}


@app.get("/api/profile")
def get_profile() -> dict[str, Any]:
    prof = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    return {
        "profile": prof,
        "analysis": analyze_personal_profile(prof),
        "path": str(PROFILE_FILE),
    }


@app.put("/api/profile")
def put_profile(payload: dict[str, Any]) -> dict[str, Any]:
    cur = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    cur.update(payload)
    cur["updated_at"] = _now_iso()
    _write_json(PROFILE_FILE, cur)
    return {"profile": cur, "analysis": analyze_personal_profile(cur)}


@app.post("/api/profile/photo/{slot}")
async def upload_profile_photo(slot: str, file: UploadFile) -> dict[str, Any]:
    if slot not in ("full_body", "face_portrait"):
        raise HTTPException(
            status_code=400, detail="slot 仅支持 full_body 或 face_portrait"
        )
    raw = await file.read()
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    if max(img.size) > 1400:
        img.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
    PERSONAL_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
    dest = PERSONAL_PHOTOS_DIR / f"{slot}.jpg"
    img.save(dest, format="JPEG", quality=90)

    cur = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    cur.setdefault("photos", {})[slot] = f"/personal-media/{slot}.jpg"
    cur["updated_at"] = _now_iso()
    _write_json(PROFILE_FILE, cur)
    return {
        "slot": slot,
        "url": f"/personal-media/{slot}.jpg",
        "local_path": str(dest),
        "profile": cur,
    }


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    settings = _load_settings()
    vision = gateway.public_config(settings)["vision"]
    return {
        "vlm_base_url": vision["base_url"],
        "vlm_model": vision["model"],
        "has_api_key": vision["has_api_key"],
        "api_key_masked": vision["api_key_masked"],
        "default_cutout_mode": settings["default_cutout_mode"],
        "rembg_installed": has_rembg(),
    }


@app.put("/api/settings")
@_locked
def put_settings(payload: dict[str, Any]) -> dict[str, Any]:
    settings = _load_settings()
    patch = {
        k[4:]: payload[k]
        for k in ("vlm_base_url", "vlm_model", "vlm_api_key")
        if k in payload
    }
    if (
        "vlm_base_url" in payload
        and payload["vlm_base_url"] != settings["vision"]["base_url"]
    ):
        patch["provider"] = "custom"
    try:
        settings = gateway.update_settings(settings, {"vision": patch})
    except (TypeError, ValueError) as exc:
        raise HTTPException(422, "视觉模型配置无效") from exc
    if "default_cutout_mode" in payload:
        settings["default_cutout_mode"] = payload["default_cutout_mode"]
    _write_json(SETTINGS_FILE, settings)
    return {"ok": True, "has_api_key": bool(settings["vision"]["api_key"])}


def _media(folder, filename, pattern):
    if not re.fullmatch(pattern, filename):
        raise HTTPException(404)
    path = folder / filename
    if not path.is_file() or path.resolve().parent != folder.resolve():
        raise HTTPException(404)
    return FileResponse(path)


@app.get("/personal-media/{filename}")
def personal_media(filename: str):
    return _media(PERSONAL_PHOTOS_DIR, filename, r"[\w-]+\.(?:jpe?g|png|webp)")


PERSONAL_3D_DIR = PERSONAL_DIR / "face_3d"
_SAFE_3D_EXTS = {".html", ".glb", ".obj", ".mtl", ".ply", ".png", ".jpg", ".json", ".py"}


@app.get("/personal-3d/{filepath:path}")
def personal_3d(filepath: str):
    target = (PERSONAL_3D_DIR / filepath).resolve()
    root = PERSONAL_3D_DIR.resolve()
    if (
        not target.is_file()
        or not target.is_relative_to(root)
        or target.suffix.lower() not in _SAFE_3D_EXTS
    ):
        raise HTTPException(404)
    return FileResponse(target)


@app.get("/critic-media/{filename}")
def critic_media(filename: str):
    return _media(CRITIC_RENDERS_DIR, filename, r"crit_[a-f0-9]+(?:_after)?\.jpg")


@app.get("/anatomy-media/{filename}")
def anatomy_media(filename: str, request: Request):
    content = atlas.diagram(filename, not request.state.owner)
    if not content:
        raise HTTPException(404)
    mime = (
        "image/png"
        if content.startswith(b"\x89PNG")
        else mimetypes.guess_type(filename)[0]
    )
    return Response(content, media_type=mime)


@app.get("/api/anatomy/cards")
def anatomy_cards(
    request: Request, archetype: str | None = None, distribution: str | None = None
):
    rows = [
        c
        for c in atlas.cards(not request.state.owner or distribution == "public_safe")
        if (not archetype or archetype in c.get("archetypes", []))
        and (not distribution or distribution == c.get("distribution"))
    ]
    return {"cards": rows, "count": len(rows)}


class CriticReq(WeatherRequest):
    item_ids: list[str] = Field(min_length=1, max_length=16)
    locked_item_ids: list[str] = Field(default_factory=list)
    occasion: str = "daily"
    allow_wishlist: bool = False
    use_vlm: bool = False
    tryon_photo_base64: str | None = Field(None, max_length=12_000_000)
    archetype: str | None = None


@_locked
def _critic_input(req):
    wardrobe = _load_wardrobe()
    wishes = (
        [dict(i, is_wishlist=True) for i in _load_wishlist()]
        if req.allow_wishlist
        else []
    )
    lookup = {i["id"]: i for i in wishes + wardrobe}
    if len(set(req.item_ids)) != len(req.item_ids):
        raise HTTPException(422, "单品不能重复")
    if not set(req.item_ids) <= lookup.keys():
        raise HTTPException(404, "请使用现役衣橱单品，待购需单独开启")
    selected = [lookup[iid] for iid in req.item_ids]
    if any(
        i.get("inventory", {}).get("status", "available")
        not in ("available", "wishlist")
        or (i.get("is_wishlist") and not req.allow_wishlist)
        for i in selected
    ):
        raise HTTPException(409, "单品当前不可用")
    profile = {**_default_profile(), **_read_json(PROFILE_FILE, {})}
    return selected, wardrobe + wishes, profile


@app.post("/api/critic/references")
def critic_references(req: CriticReq):
    items, _, profile = _critic_input(req)
    return {
        "references": atlas.retrieve_references(
            items, profile, req.archetype or visual_critic.archetype(profile)
        )
    }


def _measure(items, cid=None):
    return render_collage(
        items,
        cid,
        output_dir=CRITIC_RENDERS_DIR,
        roots={"/media/": ITEMS_MEDIA_DIR, "/wishlist-media/": WISHLIST_MEDIA_DIR},
    )


def _score(items, profile, req, cid=None):
    result = visual_critic.evaluate(
        items, profile, req.weather, req.occasion, _measure(items, cid)
    )
    if cid and result["evidence_level"] == "flatlay":
        result["collage_url"] = f"/critic-media/{cid}.jpg"
    return result


def _options(before, pool, profile, req):
    return rank_repairs(
        before,
        pool,
        lambda items: _score(items, profile, req),
        req.locked_item_ids,
        req.allow_wishlist,
    )


@app.post("/api/critic/fix")
def critic_fix(req: CriticReq):
    items, pool, profile = _critic_input(req)
    before = _score(items, profile, req)
    return {"before": before, "options": _options(before, pool, profile, req)}


def _tryon(value):
    if not value:
        return None
    try:
        raw = base64.b64decode(value.split(",")[-1], validate=True)
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError()
            image.thumbnail((1440, 1440))
            out = io.BytesIO()
            ImageOps.exif_transpose(image).convert("RGB").save(out, "JPEG", quality=90)
            return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "请提供有效的试穿图") from exc


async def _vision(result, req, cid):
    if not req.use_vlm or not result["collage_url"] or len(result["references"]) != 2:
        return
    try:
        settings = _load_settings()
    except HTTPException:
        return
    if not gateway.slot_ready("vision", settings["vision"]):
        return
    refs = result["references"]
    diagrams = [atlas.diagram(r["image"].split("/")[-1], False) for r in refs]
    photo = await run_in_threadpool(_tryon, req.tryon_photo_base64)
    context = {
        "occasion": req.occasion,
        "archetype_id": result["archetype_id"],
        "weather": {
            k: (req.weather or {}).get(k)
            for k in ("temp_c", "feels_like_c", "is_rainy", "wind_kmh")
        },
        "references": [r["title"] for r in refs],
    }
    try:
        reply = await asyncio.wait_for(
            gateway.critique_outfit_with_vlm(
                CRITIC_RENDERS_DIR / f"{cid}_critic.jpg",
                diagrams,
                settings,
                context,
                photo,
            ),
            timeout=35,
        )
    except (gateway.GatewayError, TimeoutError, httpx.HTTPError, OSError, ValueError):
        return
    visual_critic.apply_vlm(result, reply, bool(photo))


@_locked
def _save_critique(result):
    history = _records(CRITIC_HISTORY_FILE)
    _write_json(CRITIC_HISTORY_FILE, [result, *history])


@app.post("/api/critic/review")
async def critic_review(req: CriticReq):
    items, pool, profile = _critic_input(req)
    cid = "crit_" + uuid.uuid4().hex
    before = await run_in_threadpool(_score, items, profile, req, cid)
    before.update(critique_id=cid, created_at=_now_iso())
    before["legacy_scores"] = evaluate_outfit(items, profile, req.weather)["scores"]
    baseline = before["overall"]
    await _vision(before, req, cid)
    if before["mode"] == "vlm":
        before["offline_overall"] = baseline
        before["evidence"]["inferred"].append(
            "换装仅在本机重验。预计分差以改后离线分与本次视觉分之差计算。"
        )
    options = await run_in_threadpool(_options, before, pool, profile, req)
    if options and options[0]["after"]["overall"] > baseline:
        attach_best(before, options)
    if before["after"]:
        after = before["after"]
        if after["evidence_level"] == "flatlay":
            await run_in_threadpool(_measure, after["items"], cid + "_after")
            after["collage_url"] = f"/critic-media/{cid}_after.jpg"
    await run_in_threadpool(_save_critique, before)
    return before


@app.get("/api/critiques/{critique_id}")
def get_critique(critique_id: str, request: Request):
    if critique_id.startswith("demo_"):
        return demo.lookup(critique_id)
    if not request.state.owner:
        raise HTTPException(401, "请先解锁私人模式")
    for row in _records(CRITIC_HISTORY_FILE):
        if row["critique_id"] == critique_id:
            return row
    raise HTTPException(404, "无此验收单")


def _bundle(scope):
    return MUSE_DIR / f"fitforge-muse-{scope}.zip"


@app.get("/api/muse/status")
def muse_status(request: Request):
    result = {"download_urls": {}}
    for scope in ("public", "private") if request.state.owner else ("public",):
        archive = _bundle(scope)
        ready = archive.is_file() and not archive.is_symlink()
        folder = MUSE_DIR / ("public-demo" if scope == "public" else scope)
        report = _read_json(folder / "validation_report.json", {})
        summary = {
            k: report[k]
            for k in ("scope", "version", "ok", "images", "cards", "wardrobe", "rules")
            if k in report
        }
        if ready:
            info = archive.stat()
            summary.update(
                size_bytes=info.st_size,
                built_at=datetime.fromtimestamp(info.st_mtime, UTC).isoformat(),
            )
        summary.update(
            card_count=summary.get("cards", 0), image_count=summary.get("images", 0)
        )
        result[scope + "_ready"] = ready
        result[scope + "_manifest"] = summary
        result["download_urls"][scope] = f"/api/muse/download/{scope}"
    return result


@app.post("/api/muse/rebuild")
def rebuild_muse(request: Request):
    if not _muse_lock.acquire(blocking=False):
        raise HTTPException(409, "打包进行中")
    try:
        subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts/build_muse_bundle.py"),
                "--mode",
                "both",
            ],
            cwd=PROJECT_ROOT,
            capture_output=True,
            timeout=600,
            check=True,
        )
    except (subprocess.SubprocessError, OSError) as exc:
        raise HTTPException(503, "打包失败，请检查图谱与素材是否齐备") from exc
    finally:
        _muse_lock.release()
    return muse_status(request)


@app.get("/api/muse/download/{scope}")
def download_muse(scope: Literal["private", "public"]):
    archive = _bundle(scope)
    if not archive.is_file() or archive.is_symlink():
        raise HTTPException(404, "尚未生成此包")
    return FileResponse(archive, filename=archive.name, media_type="application/zip")


if __name__ == "__main__":
    print(f"Desktop  http://127.0.0.1:{PORT}", flush=True)
    for address in lan_ips():
        print(f"Mobile   http://{address}:{PORT}/m", flush=True)
    print(f"OpenAPI  http://127.0.0.1:{PORT}/docs", flush=True)
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
