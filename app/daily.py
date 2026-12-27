"""Wear journal, wash reminders and distinct-day signature promotion."""

import hashlib
import json
import uuid
from collections import defaultdict
from datetime import date as Date
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StrictBool

from rule_engine import _layer_role


class Checkin(BaseModel):
    date: Date = Field(default_factory=Date.today)
    outfit_id: str | None = None
    title: str | None = None
    item_ids: list[str] = Field(min_length=1)
    weather: dict | None = None
    occasion: str | None = None
    rating: int = Field(ge=1, le=5, strict=True)
    would_repeat: StrictBool
    notes: str | None = None


class Laundry(BaseModel):
    in_laundry: StrictBool


def signatures(events):
    groups = defaultdict(dict)
    for event in events:
        if event["rating"] >= 4 and event["would_repeat"]:
            groups[tuple(event["core_item_ids"])][event["date"]] = event
    result = {"formulas": [], "candidates": []}
    for ids, days in groups.items():
        count = len(days)
        latest = days[max(days)]
        digest = hashlib.sha256(json.dumps(ids).encode()).hexdigest()[:16]
        result["formulas" if count >= 3 else "candidates"].append(
            {
                "formula_id": "formula_" + digest,
                "item_ids": list(ids),
                "title": latest["title"],
                "wears": count,
                "required": 3,
                "promoted": count >= 3,
                "progress": f"{count}/3",
                "last_worn": max(days),
                "avg_rating": round(sum(e["rating"] for e in days.values()) / count, 2),
            }
        )
    return result


def laundry_items(items):
    result = []
    for item in items:
        inv = item.get("inventory", {})
        active = inv.get("status") == "laundry"
        if active or inv.get("needs_wash"):
            result.append(
                {
                    "item_id": item["id"],
                    "name": item.get("name"),
                    "status": "laundry" if active else "needs_wash",
                    "wears_since_wash": inv.get("wears_since_wash", 0),
                }
            )
    return result


def build_router(store):
    router = APIRouter(prefix="/api/daily")

    @router.post("/checkin")
    def checkin(req: Checkin):
        with store._store_lock:
            wardrobe = store._load_wardrobe()
            selected = [i for i in wardrobe if i["id"] in req.item_ids]
            if len(selected) != len(set(req.item_ids)):
                raise HTTPException(404, "打卡仅限真实衣橱单品")
            events = store._records(store.DAILY_FILE)
            day = req.date.isoformat()
            core = []
            for item in selected:
                inv = item.setdefault("inventory", {})
                if inv.get("status", "available") != "available" or item.get(
                    "is_wishlist"
                ):
                    raise HTTPException(409, "请先将单品恢复为可穿状态")
                role = _layer_role(item)
                if role not in ("bag", "accessory", "shoes"):
                    core.append(item["id"])
                threshold = inv.get("wash_threshold") or {
                    "top": 1,
                    "mid_layer": 3,
                    "bottom": 5,
                    "outerwear": 10,
                    "one_piece": 2,
                }.get(role)
                inv["wear_count"] = inv.get("wear_count", 0) + 1
                inv["wears_since_wash"] = inv.get("wears_since_wash", 0) + 1
                inv["last_worn_at"] = max(day, inv.get("last_worn_at") or "")
                inv["needs_wash"] = bool(
                    threshold and inv["wears_since_wash"] >= threshold
                )
            event = req.model_dump(mode="json")
            event.update(
                id="wear_" + uuid.uuid4().hex[:16],
                title=req.title or " × ".join(i.get("name", i["id"]) for i in selected),
                item_ids=list(dict.fromkeys(req.item_ids)),
                core_item_ids=sorted(core or set(req.item_ids)),
            )
            updated = [event, *events]
            store._write_json(store.DAILY_FILE, updated)
            try:
                store._save_wardrobe(wardrobe)
            except OSError:
                store._write_json(store.DAILY_FILE, events)
                raise
            return dict(
                ok=True,
                event=event,
                laundry_items=laundry_items(wardrobe),
                **signatures(updated),
            )

    @router.get("/calendar")
    def calendar(
        month: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
    ):
        month = month or Date.today().strftime("%Y-%m")
        with store._store_lock:
            events = store._records(store.DAILY_FILE)
            laundry = laundry_items(store._load_wardrobe())
        days = {e["date"] for e in events}
        streak = 0
        today = Date.today()
        while (today - timedelta(days=streak)).isoformat() in days:
            streak += 1
        progress = signatures(events)
        return {
            "month": month,
            "events": [e for e in events if e["date"].startswith(month)],
            "streak_days": streak,
            "laundry_items": laundry,
            "formulas": progress["formulas"] + progress["candidates"],
        }

    @router.post("/laundry/{item_id}")
    def laundry(item_id: str, req: Laundry):
        with store._store_lock:
            wardrobe = store._load_wardrobe()
            item = next((i for i in wardrobe if i["id"] == item_id), None)
            if not item:
                raise HTTPException(404, "未找到单品")
            inv = item.setdefault("inventory", {})
            if req.in_laundry:
                inv["status"] = "laundry"
            else:
                inv.update(status="available", wears_since_wash=0, needs_wash=False)
            store._save_wardrobe(wardrobe)
            return {"ok": True, "item": item, "laundry_items": laundry_items(wardrobe)}

    @router.get("/formulas")
    def formulas():
        return signatures(store._records(store.DAILY_FILE))

    return router
