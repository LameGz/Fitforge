"""Default-deny HTTP boundary shared by every mounted app and API version."""

import hashlib
import hmac
import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, SecretStr

router = APIRouter()
COOKIE = "fitforge_owner"
_SECRET = secrets.token_bytes(32)
_TTL = 12 * 3600
_PUBLIC = {
    "/api/session",
    "/api/health",
    "/api/weather",
    "/api/anatomy/cards",
    "/api/muse/status",
    "/api/muse/download/public",
    "/",
    "/m",
    "/studio",
    "/wardrobe",
    "/wishlist",
    "/profile",
    "/ai",
    "/manifest.webmanifest",
    "/sw.js",
    "/icon-192.png",
    "/icon-512.png",
    "/favicon.svg",
}
_PREFIXES = (
    "/api/demo/",
    "/api/critiques/demo_",
    "/anatomy-media/",
    "/m/",
    "/static/",
    "/assets/",
)


def public_demo():
    return os.getenv("FITFORGE_PUBLIC_DEMO") == "1"


def _pin():
    return os.getenv("FITFORGE_OWNER_PIN", "").encode()


def _sign(value):
    return hmac.digest(_SECRET, _pin() + b"\0" + value.encode(), "sha256").hex()


def owner(request):
    if public_demo():
        return False
    if not _pin():
        return True
    stamp, _, sig = request.cookies.get(COOKIE, "").partition(".")
    return (
        len(stamp) <= 12
        and stamp.isascii()
        and stamp.isdecimal()
        and 0 <= time.time() - int(stamp) < _TTL
        and hmac.compare_digest(_sign(stamp).encode(), sig.encode())
    )


async def enforce(request, call_next):
    path = request.scope["path"]
    request.state.owner = owner(request)
    if not request.state.owner:
        public = path in _PUBLIC or path.startswith(_PREFIXES)
        if not public_demo() and path in {"/api/owner/unlock", "/api/owner/lock"}:
            public = True
        if not public:
            return JSONResponse(
                {"detail": "请先解锁私人模式"},
                status_code=401,
                headers={"Cache-Control": "no-store"},
            )
    response = await call_next(request)
    if path.startswith(
        (
            "/api/",
            "/personal-media/",
            "/personal-3d/",
            "/media/",
            "/critic-media/",
            "/anatomy-media/",
        )
    ):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@router.get("/api/session")
def session(request: Request):
    return {
        "mode": "public_demo" if public_demo() else "private",
        "public_demo_only": public_demo(),
        "owner_pin_configured": bool(_pin()),
        "owner_unlocked": request.state.owner,
        "app_name": "Fitforge",
        "version": "2.0.0",
    }


class Unlock(BaseModel):
    pin: SecretStr


@router.post("/api/owner/unlock")
def unlock(payload: Unlock, request: Request, response: Response):
    if public_demo() or not hmac.compare_digest(
        hashlib.sha256(_pin()).digest(),
        hashlib.sha256(payload.pin.get_secret_value().encode()).digest(),
    ):
        raise HTTPException(401, "解锁失败")
    stamp = str(int(time.time()))
    response.set_cookie(
        COOKIE,
        stamp + "." + _sign(stamp),
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return {"ok": True, "owner_unlocked": True}


@router.post("/api/owner/lock")
def lock(response: Response):
    response.delete_cookie(COOKIE, httponly=True, samesite="strict")
    return {"ok": True, "owner_unlocked": not bool(_pin())}
