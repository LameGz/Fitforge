"""Fitforge v2 integration tests. All writable stores are isolated."""

import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError

import atlas
import collage_renderer as renderer
import demo
import llm_gateway as gateway
import mcp_server
import server
import visual_critic as critic


class FitforgeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=server.APP_DIR)))
        self.root = root
        self.enterContext(
            patch.dict(os.environ, FITFORGE_PUBLIC_DEMO="", FITFORGE_OWNER_PIN="")
        )
        self.enterContext(
            patch.multiple(
                server,
                WARDROBE_FILE=root / "wardrobe.json",
                WISHLIST_FILE=root / "wishlist.json",
                PROFILE_FILE=root / "profile.json",
                SETTINGS_FILE=root / "settings.json",
                DAILY_FILE=root / "daily_events.json",
                CRITIC_HISTORY_FILE=root / "history.json",
                CRITIC_RENDERS_DIR=root / "renders",
                PERSONAL_PHOTOS_DIR=root / "photos",
                ITEMS_MEDIA_DIR=root / "items",
                MUSE_DIR=root / "bundles",
                WEATHER_CACHE_FILE=root / "weather.json",
            )
        )
        server.PERSONAL_PHOTOS_DIR.mkdir()
        (server.PERSONAL_PHOTOS_DIR / "full_body.jpg").write_bytes(b"private")
        self.items = demo._pool("broad_athletic")
        for n, i in enumerate(self.items):
            i["id"] = f"unit_{n}"
            i["assets"] = {"cutout": f"/media/{n}.png"}
            server.ITEMS_MEDIA_DIR.mkdir(exist_ok=True)
            image = Image.new("RGBA", (200, 200), i["appearance"]["palette"][0]["hex"])
            image.save(server.ITEMS_MEDIA_DIR / f"{n}.png")
        server._save_wardrobe(self.items)
        self.ids = [i["id"] for i in self.items[:-1]]
        self.client = self.enterContext(TestClient(server.app))
        self.post = self.enterContext(
            patch.object(
                httpx.AsyncClient,
                "post",
                side_effect=AssertionError("unexpected network"),
            )
        )

    def review(self, **kwargs):
        r = self.client.post(
            "/api/critic/review", json={"item_ids": self.ids, **kwargs}
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def assert_locked(self):
        for path in (
            "/personal-media/full_body.jpg",
            "/personal-media/missing",
            "/media/a.png",
            "/api/profile",
            "/api/items",
            "/api/outfits",
            "/api/v1/context",
            "/api/settings",
            "/api/llm/providers",
            "/api/llm/config",
            "/api/llm/test",
            "/api/daily/calendar",
            "/api/critic/review",
            "/api/muse/download/private",
            "/api/muse/rebuild",
            "/api/wishlist",
            "/critic-media/crit_abc.jpg",
            "/api/critiques/crit_abc",
        ):
            for method in ("GET", "POST", "OPTIONS"):
                self.assertEqual(
                    self.client.request(method, path).status_code, 401, (method, path)
                )
        self.assertNotIn("profile_file", self.client.get("/api/health").json())
        self.assertNotIn("private", self.client.get("/api/muse/status").text)
        self.assertFalse(self.client.get("/api/session").json()["owner_unlocked"])

    def test_owner_cookie(self):
        path = "/personal-media/full_body.jpg"
        self.assertEqual(self.client.get(path).content, b"private")
        os.environ["FITFORGE_OWNER_PIN"] = "0123"
        self.assert_locked()
        self.assertEqual(
            self.client.post("/api/owner/unlock", json={"pin": "123"}).status_code, 401
        )
        res = self.client.post("/api/owner/unlock", json={"pin": "0123"})
        self.assertIn("HttpOnly", res.headers["set-cookie"])
        self.assertEqual(self.client.get(path).content, b"private")
        self.assertTrue(self.client.get("/api/session").json()["owner_unlocked"])
        self.client.post("/api/owner/lock")
        self.assertEqual(self.client.get(path).status_code, 401)
        self.client.cookies.set("fitforge_owner", "9999999999.forged")
        self.assertEqual(self.client.get(path).status_code, 401)

    def test_public_demo_boundary(self):
        os.environ.update(FITFORGE_PUBLIC_DEMO="1", FITFORGE_OWNER_PIN="1234")
        self.assert_locked()
        self.assertEqual(
            self.client.post("/api/owner/unlock", json={"pin": "1234"}).status_code, 401
        )
        for c in self.client.get("/api/anatomy/cards").json()["cards"]:
            self.assertIn(c["license"], ("redrawn", "owned"))
            self.assertEqual(c["distribution"], "public_safe")
            self.assertNotIn("real_image_private", c)
        self.assertEqual(self.client.get("/m/r/sample").status_code, 200)
        self.assertEqual(
            self.client.get("/api/demo/assets/unit_0/cutout.png").status_code, 404
        )

    def test_demo(self):
        os.environ["FITFORGE_PUBLIC_DEMO"] = "1"
        with patch.object(
            server, "_records", side_effect=AssertionError("private store read")
        ):
            response = self.client.get("/api/demo/archetypes")
            for private in (
                "南通",
                "/personal-media",
                "/media/",
                "unit_",
                "local_dir",
                "real_image_private",
            ):
                self.assertNotIn(private, response.text)
            rows = response.json()["archetypes"]
            self.assertEqual(
                [(r["height_cm"], r["weight_kg"]) for r in rows],
                [(183, 82), (172, 60), (175, 85)],
            )
            for row, build in zip(rows, ("inverted", "h_slim", "o_stocky")):
                aid = row["archetype_id"]
                self.assertEqual(len(row["style_cards"]), 3)
                self.assertEqual(
                    self.client.get("/api/demo/archetypes/" + aid).json(), row
                )
                result = self.client.post(
                    "/api/demo/onboarding",
                    json={
                        "build": build,
                        "height_cm": 170,
                        "weight_kg": 62,
                        "contrast": "medium",
                        "styles": ["retro"],
                    },
                ).json()
                self.assertEqual(result["archetype_id"], aid)
                before = result["featured_critique"]
                self.assertEqual(before["mode"], "demo_precomputed")
                self.assertGreater(before["after"]["overall"], before["overall"])
                self.assertEqual(
                    self.client.get("/api/critiques/" + before["critique_id"]).json(),
                    before,
                )
                self.assertEqual(
                    self.client.get(result["reference_diagram_url"]).status_code, 200
                )
                self.assertEqual(
                    self.client.get(row["items"][0]["assets"]["cutout"]).status_code,
                    200,
                )
                payload = {"archetype_id": aid, "item_ids": before["item_ids"]}
                self.assertEqual(
                    self.client.post("/api/demo/critique", json=payload).json(), before
                )
                payload["weather"] = {"temp_c": 5, "city": "private city"}
                custom = self.client.post("/api/demo/critique", json=payload).json()
                self.assertEqual(custom["mode"], "offline")
                self.assertEqual(
                    self.client.get("/api/critiques/" + custom["critique_id"]).json(),
                    custom,
                )
                payload["item_ids"] = self.ids
                self.assertEqual(
                    self.client.post("/api/demo/critique", json=payload).status_code,
                    422,
                )
            self.assertEqual(self.client.get(before["collage_url"]).status_code, 200)

    def test_atlas_fallback(self):
        with patch.object(atlas, "ROOT", self.root):
            self.assertEqual(len(atlas.cards(True)), 6)
            refs = atlas.retrieve_references(self.items, {}, atlas.TYPES[0], True)
            self.assertEqual(refs[0]["polarity"], "positive")
            self.assertIn(refs[1]["polarity"], ("detail", "counterexample"))
            self.assertTrue(
                all(
                    r["matched_on"] and r["image"].startswith("/anatomy-media/")
                    for r in refs
                )
            )
            self.assertEqual(self.client.get(refs[0]["image"]).status_code, 200)

    def test_mask_occlusion(self):
        places = [
            {"x": 0.5, "y": 0.5, "scale": 1, "z": n, "item_id": i["id"], "rotation": 0}
            for n, i in enumerate(self.items[:2])
        ]
        result = renderer.render_collage(
            self.items[:2], placements=places, roots={"/media/": server.ITEMS_MEDIA_DIR}
        )
        self.assertEqual(result["visible"]["unit_0"], 0)
        self.assertEqual(result["color_ratio"]["base"][0]["ratio"], 1)
        Image.new("RGBA", (200, 200), (255, 0, 0, 128)).save(
            server.ITEMS_MEDIA_DIR / "1.png"
        )
        result = renderer.render_collage(
            self.items[:2], placements=places, roots={"/media/": server.ITEMS_MEDIA_DIR}
        )
        self.assertAlmostEqual(
            result["color_ratio"]["base"][0]["ratio"], 128 / 255, places=5
        )

    def test_review_and_fix(self):
        result = self.review(use_vlm=True)
        self.post.assert_not_called()
        self.assertEqual(result["mode"], "offline")
        self.assertEqual(set(result["dims"]), set(critic.DIMS))
        self.assertEqual(result["fatal"][0]["code"], "C1")
        self.assertEqual(result["one_fix"]["replacement_item_id"], "unit_4")
        after = result["after"]
        self.assertGreater(after["overall"], result["overall"])
        self.assertEqual(len(set(result["item_ids"]) ^ set(after["item_ids"])), 2)
        self.assertEqual(
            result["one_fix"]["expected_delta"], after["overall"] - result["overall"]
        )
        for r in (result, after):
            with Image.open(
                io.BytesIO(self.client.get(r["collage_url"]).content)
            ) as im:
                self.assertEqual(im.size, (1080, 1440))
        url = "/api/critiques/" + result["critique_id"]
        self.assertEqual(self.client.get(url).json(), result)
        locked = self.client.post(
            "/api/critic/fix",
            json={"item_ids": self.ids, "locked_item_ids": ["unit_1"]},
        ).json()
        self.assertFalse(locked["options"])
        os.environ["FITFORGE_PUBLIC_DEMO"] = "1"
        self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get(result["collage_url"]).status_code, 401)

    def test_vlm_multimodal_and_fallback(self):
        self.client.put(
            "/api/llm/config",
            json={"vision": {"provider": "qwen", "api_key": "test-key"}},
        )
        reply = {
            "headline": "整体不错但显胖",
            "dims": {k: {"note": "提升气质", "score": 79} for k in critic.DIMS},
            "wear_actions": ["百搭", "袖口向上折一次。"],
            "overall": 100,
            "grade": "S",
        }
        self.post.side_effect = None
        self.post.return_value = httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(reply)}}]}
        )
        result = self.review(use_vlm=True)
        self.assertEqual(
            (result["mode"], result["overall"], result["grade"]), ("vlm", 79, "B")
        )
        for word in critic.BANNED:
            self.assertNotIn(word, json.dumps(result, ensure_ascii=False))
        content = self.post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertEqual(len(content), 4)
        data = base64.b64decode(content[1]["image_url"]["url"].split(",")[1])
        self.assertEqual(
            data,
            (
                server.CRITIC_RENDERS_DIR / (result["critique_id"] + "_critic.jpg")
            ).read_bytes(),
        )
        raw = base64.b64encode((server.ITEMS_MEDIA_DIR / "0.png").read_bytes()).decode()
        result = self.review(use_vlm=True, tryon_photo_base64=raw)
        self.assertEqual(result["evidence_level"], "try_on")
        self.assertEqual(
            len(self.post.call_args.kwargs["json"]["messages"][0]["content"]), 5
        )
        self.assertNotIn(raw, server.CRITIC_HISTORY_FILE.read_text("utf8"))
        self.post.side_effect = httpx.ReadTimeout("timeout")
        self.assertEqual(self.review(use_vlm=True)["mode"], "offline")
        self.post.reset_mock()
        self.assertEqual(self.review(use_vlm=False)["mode"], "offline")
        self.post.assert_not_called()

    def test_fatal_regions_and_grades(self):
        outer, top, bottom, shoe = self.items[:4]
        bottom["construction"].update(leg_shape="skinny", waist_rise="low")
        shoe["styling"]["formality"] = 0.1
        colors = renderer.ratios([("#FF0000", 1), ("#0044FF", 1)])
        result = critic.evaluate(
            [outer, top, bottom, shoe],
            {},
            occasion="formal",
            measurement={"color_ratio": colors},
        )
        self.assertEqual([f["code"] for f in result["fatal"]], list(critic.ISSUES))
        for f in result["fatal"]:
            x, y, w, h = f["bbox"]
            self.assertTrue(0 <= x < x + w <= 1 and 0 <= y < y + h <= 1)
        for score, grade in zip((90, 80, 70, 60, 59), "SABCD"):
            self.assertEqual(
                critic.grade({"dims": {k: {"score": score} for k in critic.DIMS}})[
                    "grade"
                ],
                grade,
            )

    def test_laundry_and_wishlist_repairs(self):
        self.client.post("/api/daily/laundry/unit_4", json={"in_laundry": True})
        wish = dict(
            self.items[-1],
            id="wish",
            is_wishlist=True,
            inventory={"status": "wishlist"},
        )
        server._write_json(server.WISHLIST_FILE, [wish])
        body = {"item_ids": self.ids}
        self.assertFalse(
            self.client.post("/api/critic/fix", json=body).json()["options"]
        )
        body["allow_wishlist"] = True
        options = self.client.post("/api/critic/fix", json=body).json()["options"]
        self.assertEqual(
            [o["one_fix"]["replacement_item_id"] for o in options], ["wish"]
        )

    def test_muse_access(self):
        server.MUSE_DIR.mkdir()
        for scope in ("public", "private"):
            server._bundle(scope).write_bytes(scope.encode())
        self.assertTrue(self.client.get("/api/muse/status").json()["private_ready"])
        with patch.object(server.subprocess, "run") as build:
            self.assertEqual(self.client.post("/api/muse/rebuild").status_code, 200)
            self.assertEqual(build.call_args.args[0][-2:], ["--mode", "both"])
            os.environ["FITFORGE_PUBLIC_DEMO"] = "1"
            self.assertEqual(
                self.client.get("/api/muse/download/public").content, b"public"
            )
            self.assertNotIn("private", self.client.get("/api/muse/status").text)
            self.assertEqual(
                self.client.get("/api/muse/download/private").status_code, 401
            )
            self.assertEqual(self.client.post("/api/muse/rebuild").status_code, 401)
            build.assert_called_once()

    def test_restricted_atlas(self):
        with (
            patch.object(atlas, "ROOT", self.root),
            patch.dict(os.environ, FITFORGE_PUBLIC_DEMO="1"),
        ):
            cards = atlas.cards()
            cards[0]["license"] = "internal_only"
            cards[1]["distribution"] = "private_only"
            for row in cards:
                row["real_image_private"] = "images/private/photo.jpg"
            (self.root / "cards.jsonl").write_text(
                "\n".join(map(json.dumps, cards)), encoding="utf8"
            )
            res = self.client.get("/api/anatomy/cards")
            self.assertEqual(res.json()["count"], 4)
            self.assertNotIn("private", res.text)
            for row in cards[:2]:
                self.assertEqual(self.client.get(row["image"]).status_code, 404)

    def test_daily(self):
        for n in (1, 1, 2, 3, 4):
            event = {
                "date": f"2026-01-0{n}",
                "item_ids": self.ids,
                "rating": 4,
                "would_repeat": n != 3,
            }
            r = self.client.post("/api/daily/checkin", json=event).json()
            self.assertEqual(len(r["formulas"]), int(n == 4))
        self.assertEqual(
            self.client.get("/api/daily/formulas").json()["formulas"][0]["wears"], 3
        )
        calendar = self.client.get("/api/daily/calendar?month=2026-01").json()
        self.assertEqual(len(calendar["events"]), 5)
        self.assertTrue(calendar["laundry_items"])
        url = "/api/daily/laundry/unit_1"
        inv = self.client.post(url, json={"in_laundry": True}).json()["item"][
            "inventory"
        ]
        self.assertEqual(inv["wear_count"], 5)
        self.assertEqual(inv["wears_since_wash"], 5)
        rec = self.client.post(
            "/api/outfits/recommend", json={"include_wishlist": False}
        ).json()
        self.assertTrue(rec["count"])
        self.assertNotIn("unit_1", json.dumps(rec))
        inv = self.client.post(url, json={"in_laundry": False}).json()["item"][
            "inventory"
        ]
        self.assertEqual(
            (inv["wears_since_wash"], inv["needs_wash"], inv["status"]),
            (0, False, "available"),
        )

    def test_mcp_and_enums(self):
        self.assertEqual(
            set(mcp_server.TOOLS),
            {
                "get_wardrobe",
                "get_today_context",
                "retrieve_visual_references",
                "suggest_outfit",
                "critique_outfit",
                "preview_outfit_repair",
                "record_wear",
                "record_feedback",
            },
        )
        for key in (
            "leg_shape",
            "shoulder",
            "hem_shape",
            "waist_rise",
            "sheen",
            "texture",
        ):
            with self.assertRaises(ValidationError):
                gateway.Garment.model_validate(
                    {
                        "fabric" if key in ("sheen", "texture") else "construction": {
                            key: "fiction"
                        }
                    }
                )


if __name__ == "__main__":
    unittest.main()
