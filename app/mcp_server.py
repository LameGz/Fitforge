"""Fitforge FastMCP adapter. Start the studio first, then run
uv run --with mcp python app/mcp_server.py [--transport http]

Requests go through the studio guard and its single writer. For a PIN-locked
studio set FITFORGE_OWNER_COOKIE to an existing authenticated cookie value.
"""

import argparse
import os
from typing import Literal

try:
    import httpx
except ModuleNotFoundError:
    import httpx2 as httpx


async def _call(path, body=None, params=None):
    cookie = os.getenv("FITFORGE_OWNER_COOKIE", "")
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8765",
        trust_env=False,
        timeout=120,
        cookies={"fitforge_owner": cookie} if cookie else {},
    ) as client:
        response = await client.request(
            "POST" if body is not None else "GET",
            "/api/" + path,
            json=body,
            params=params,
        )
        if not response.is_success:
            raise RuntimeError(
                f"Fitforge HTTP {response.status_code}，请检查会话与请求参数"
            )
        return response.json()


async def get_wardrobe():
    """读取现役衣橱及洗衣状态。"""
    return {"items": (await _call("items"))["items"]}


async def get_today_context(city: str | None = None):
    """获取今日天气、体态分析与洗衣提醒。"""
    profile = await _call("profile")
    return {
        "analysis": profile["analysis"],
        "weather": await _call(
            "weather", params={"city": city or profile["profile"]["city"]}
        ),
        "laundry_items": (await _call("daily/calendar"))["laundry_items"],
    }


async def retrieve_visual_references(item_ids: list[str], archetype: str | None = None):
    """按搭配结构检索两张互补解剖参考图。"""
    return await _call(
        "critic/references", {"item_ids": item_ids, "archetype": archetype}
    )


async def suggest_outfit(
    weather: dict | None = None,
    occasion: str = "daily",
    anchor_item_id: str | None = None,
    include_wishlist: bool = False,
):
    """根据体感、场合和锚点单品推荐可穿搭配。"""
    return await _call(
        "outfits/recommend",
        {
            "weather": weather,
            "occasion": occasion,
            "anchor_item_id": anchor_item_id,
            "include_wishlist": include_wishlist,
        },
    )


async def critique_outfit(
    item_ids: list[str],
    weather: dict | None = None,
    occasion: str = "daily",
    use_vlm: bool = False,
):
    """验收指定搭配。仅在明确允许发送拼图时打开视觉模型。"""
    return await _call(
        "critic/review",
        {
            "item_ids": item_ids,
            "weather": weather,
            "occasion": occasion,
            "use_vlm": use_vlm,
        },
    )


async def preview_outfit_repair(
    item_ids: list[str],
    locked_item_ids: list[str] | None = None,
    weather: dict | None = None,
    allow_wishlist: bool = False,
):
    """预览三种单件替换及验收分差。"""
    return await _call(
        "critic/fix",
        {
            "item_ids": item_ids,
            "locked_item_ids": locked_item_ids or [],
            "weather": weather,
            "allow_wishlist": allow_wishlist,
        },
    )


async def record_wear(
    item_ids: list[str],
    rating: int,
    would_repeat: bool,
    date: str | None = None,
    notes: str = "",
):
    """写入一次实际穿着与反馈，日期为 YYYY-MM-DD。"""
    payload = {
        "item_ids": item_ids,
        "rating": rating,
        "would_repeat": would_repeat,
        "notes": notes,
    }
    if date:
        payload["date"] = date
    return await _call("daily/checkin", payload)


async def record_feedback(
    outfit_id: str, rating: Literal[1, 2, 3, 4, 5], would_repeat: bool, notes: str = ""
):
    """为保存的搭配记录反馈，不增加穿着次数。"""
    import re

    if not re.fullmatch(r"[\w-]+", outfit_id):
        raise ValueError("无效搭配编号")
    return await _call(
        f"outfits/{outfit_id}/feedback",
        {"rating": rating, "would_repeat": would_repeat, "notes": notes},
    )


TOOLS = {
    f.__name__: f
    for f in (
        get_wardrobe,
        get_today_context,
        retrieve_visual_references,
        suggest_outfit,
        critique_outfit,
        preview_outfit_repair,
        record_wear,
        record_feedback,
    )
}


def build_mcp_server():
    try:
        from mcp.server.mcpserver import MCPServer
    except ImportError:
        from mcp.server.fastmcp import FastMCP

        server = FastMCP("Fitforge", host="127.0.0.1", port=8766)
    else:
        server = MCPServer("Fitforge")
    for tool in TOOLS.values():
        server.tool()(tool)
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--transport", choices=["stdio", "http", "streamable-http"], default="stdio"
    )
    transport = parser.parse_args().transport
    server = build_mcp_server()
    if transport == "stdio":
        server.run()
    else:
        kwargs = (
            {}
            if hasattr(server.settings, "port")
            else {"host": "127.0.0.1", "port": 8766}
        )
        server.run(transport="streamable-http", **kwargs)
