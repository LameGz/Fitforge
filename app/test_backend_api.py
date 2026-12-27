"""End-to-end routes against temporary stores. No model account or live network required."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from PIL import Image

import llm_gateway as gateway
import rule_engine
import server

KEY = "sk-backend-test-key3f9a"
TOKEN = "external-test-token"
CHAT = "/api/llm/stylist-chat"
CONFIG = "/api/llm/config"
TEST = "/api/llm/test"


def completion(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


class BackendTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        stores = patch.multiple(
            server,
            SETTINGS_FILE=root / "settings.local.json",
            WARDROBE_FILE=root / "wardrobe.json",
            WISHLIST_FILE=root / "wishlist.json",
            OUTFITS_FILE=root / "outfits.json",
            PROFILE_FILE=root / "profile.json",
            ITEMS_MEDIA_DIR=root / "items",
            DIST_DIR=root / "dist",
        )
        self.original_outfits = server._load_outfits()
        self.all_items = {i["id"]: i for i in server._load_wardrobe() + server._load_wishlist()}
        stores.start()
        self.addCleanup(stores.stop)
        ids = ["item_u01_detroit", "item_u20_white_tee", "item_u08_retro_jeans", "item_u16_samba_retro"]
        self.items = [self.all_items[i] for i in ids]
        self.wish = self.all_items["wish_brown_belt"]
        server._write_json(server.WARDROBE_FILE, self.items)
        server._write_json(server.WISHLIST_FILE, [self.wish])
        server._write_json(
            server.PROFILE_FILE, {"height_cm": 182, "weight_kg": 84, "shoulder_type": "broad"}
        )
        self.client = self.enterContext(TestClient(server.app))
        self.post = self.enterContext(patch.object(httpx.AsyncClient, "post"))
        self.post.side_effect = AssertionError("Unexpected external model call")

    def mock_response(self, response):
        self.post.side_effect = None
        self.post.return_value = response

    def configure(self, **data):
        res = self.client.put(CONFIG, json=data)
        self.assertEqual(res.status_code, 200, res.text)
        for secret in (KEY, TOKEN, "header-secret"):
            self.assertNotIn(secret, res.text)
        return res.json()["config"]

    def test_health_spa_and_cors(self):
        health = self.client.get("/api/health").json()
        self.assertEqual((health["wardrobe_count"], health["wishlist_count"]), (4, 1))
        self.assertEqual(health["frontend_mode"], "legacy_static")
        self.assertTrue(health["lan_urls"][0].endswith(":8765"))
        self.assertEqual(health["llm_ready"], {"chat": False, "vision": False, "tryon": False})
        self.assertEqual(self.client.get("/m").content, (server.STATIC_DIR / "index.html").read_bytes())
        server.DIST_DIR.mkdir()
        files = [
            "index.html",
            "manifest.webmanifest",
            "sw.js",
            "icon-192.png",
            "icon-512.png",
            "favicon.svg",
        ]
        for filename in files:
            (server.DIST_DIR / filename).write_text(filename, encoding="utf8")
            if filename != "index.html":
                self.assertEqual(self.client.get("/" + filename).text, filename)
        for route in ("/", "/m", "/m/camera", "/studio", "/wardrobe", "/wishlist", "/profile", "/ai"):
            self.assertEqual(self.client.get(route).text, "index.html")
        self.assertEqual(self.client.get("/api/health").json()["frontend_mode"], "vue_dist")
        for origin, allowed in [
            ("http://localhost:5173", True),
            ("http://192.168.2.9:5173", True),
            ("https://other.example", False),
        ]:
            resp = self.client.options(
                CONFIG, headers={"Origin": origin, "Access-Control-Request-Method": "PUT"}
            )
            self.assertEqual(resp.headers.get("access-control-allow-origin") == origin, allowed)

    def test_presets_config_and_migration(self):
        server._write_json(
            server.SETTINGS_FILE,
            {"vlm_base_url": "https://example.org/v1", "vlm_model": "legacy-vlm", "vlm_api_key": KEY},
        )
        providers = self.client.get("/api/llm/providers")
        self.assertNotIn(KEY, providers.text)
        info = providers.json()
        self.assertEqual(len(info["providers"]), 9)
        self.assertEqual({p["id"] for p in info["presets"]}, set(gateway.PROVIDER_PRESETS))
        self.assertEqual(info["config"]["vision"]["model"], "legacy-vlm")
        self.assertNotIn("vlm_api_key", json.loads(server.SETTINGS_FILE.read_text("utf8")))
        cfg = self.configure(
            chat={"provider": "deepseek", "api_key": KEY},
            external_api_key=TOKEN,
            tryon={
                "provider": "custom",
                "base_url": "https://example.org/hook",
                "extra_headers": {"X-Key": "header-secret"},
            },
        )
        self.assertTrue(cfg["external_api_key_enabled"])
        self.assertTrue(cfg["tryon"]["ready"])
        self.assertEqual(cfg["chat"]["api_key_masked"], "sk-****3f9a")
        cfg = self.configure(chat={"api_key": " ", "model": "deepseek-reasoner"}, external_api_key="")
        self.assertTrue(cfg["chat"]["has_api_key"])
        self.assertEqual(server._load_settings()["chat"]["api_key"], KEY)
        self.assertEqual(server._load_settings()["external_api_key"], TOKEN)
        self.assertNotIn(KEY, self.client.get("/api/settings").text)
        self.client.put("/api/settings", json={"vlm_model": "updated", "vlm_api_key": ""})
        self.assertEqual(server._load_settings()["vision"]["api_key"], KEY)
        self.assertFalse(self.configure(chat={"clear_api_key": True})["chat"]["has_api_key"])
        self.assertEqual(
            self.client.put(CONFIG, json={"vision": {"base_url": "file:///bad"}}).status_code, 422
        )

    def test_handshake_override_proxy_and_errors(self):
        self.configure(chat={"api_key": KEY})
        self.mock_response(completion("OK"))
        with patch.object(httpx, "AsyncClient", wraps=httpx.AsyncClient) as ctor:
            result = self.client.post(TEST, json={"slot": "chat"}).json()
            self.assertTrue(ctor.call_args.kwargs["trust_env"])
            self.assertEqual(result["reply_preview"], "OK")
            self.assertEqual(self.post.call_args.kwargs["json"]["max_tokens"], 16)
            self.assertEqual(self.post.call_args.kwargs["headers"]["Authorization"], "Bearer " + KEY)
            for host in ("127.0.0.1", "localhost"):
                override = {"provider": "ollama", "base_url": f"http://{host}:11434/v1"}
                result = self.client.post(TEST, json={"slot": "chat", "override": override}).json()
                self.assertTrue(result["ok"])
                self.assertFalse(ctor.call_args.kwargs["trust_env"])
                self.assertNotIn("Authorization", self.post.call_args.kwargs["headers"])
        override = {"base_url": "https://new.example/v1", "api_key": ""}
        self.assertFalse(self.client.post(TEST, json={"slot": "chat", "override": override}).json()["ok"])
        self.assertEqual(server._load_settings()["chat"]["api_key"], KEY)
        self.mock_response(httpx.Response(401, text=KEY))
        fail = self.client.post(TEST, json={"slot": "chat"})
        self.assertFalse(fail.json()["ok"])
        self.assertIn("401", fail.json()["error"])
        self.assertNotIn(KEY, fail.text)
        self.post.side_effect = httpx.ReadTimeout(KEY)
        self.assertIn("超时", self.client.post(TEST, json={"slot": "chat"}).json()["error"])

    def test_validation_and_custom_headers(self):
        for url, data in [(CONFIG, [{"api_key": KEY}]), (TEST, {"override": {"api_key": KEY}})]:
            res = self.client.post(url, json=data) if url == TEST else self.client.put(url, json=data)
            self.assertEqual(res.status_code, 422)
            self.assertNotIn(KEY, res.text)
        for url, data in [
            (CHAT, {"message": "测试"}),
            ("/api/v1/evaluate", {"item_ids": []}),
            ("/api/v1/recommend", {}),
        ]:
            self.assertEqual(
                self.client.post(url, json={**data, "weather": {"temp_c": "bad"}}).status_code, 422
            )
        self.configure(
            chat={
                "provider": "custom",
                "base_url": "https://example.org/v1",
                "model": "local",
                "extra_headers": {"X-Api-Key": "header-secret"},
            }
        )
        self.mock_response(completion("OK"))
        self.assertTrue(self.client.post(TEST, json={"slot": "chat"}).json()["ok"])
        self.assertEqual(self.post.call_args.kwargs["headers"]["X-Api-Key"], "header-secret")
        self.assertNotIn("header-secret", self.client.get("/api/llm/providers").text)

    def test_offline_and_recommendation(self):
        req = {"include_wishlist": False, "weather": {"temp_c": 15}}
        original = self.client.post("/api/outfits/recommend", json=req).json()
        self.assertTrue(original["count"])
        self.assertEqual(self.client.post("/api/v1/recommend", json=req).json(), original)
        for route in (CHAT, "/api/v1/chat"):
            result = self.client.post(route, json={"message": "周末怎么穿？", **req}).json()
            self.assertFalse(result["configured"])
            self.assertEqual(result["recommended_item_ids"], original["recommendations"][0]["item_ids"])
            self.assertTrue(result["canvas_items"])
            self.assertTrue(result["wear_notes"])
            self.assertEqual(
                self.client.post(
                    "/api/v1/evaluate",
                    json={"item_ids": result["recommended_item_ids"], "weather": req["weather"]},
                ).json(),
                result["evaluation"],
            )
        server._write_json(server.WARDROBE_FILE, [])
        self.assertEqual(self.client.post(CHAT, json={"message": "怎么穿？"}).json()["canvas_items"], [])
        self.post.assert_not_called()

    def test_chat_grounding(self):
        self.configure(chat={"api_key": KEY})
        ids = [i["id"] for i in self.items]
        plan = {
            "outfit_title": "明朗通勤",
            "recommended_item_ids": [*ids, "fake", ids[1], None, {}, self.wish["id"]],
            "wear_notes": ["领口打开"],
        }
        self.mock_response(completion("试试短夹克。\n```json\n" + json.dumps(plan) + "\n```"))
        for include in (True, False):
            result = self.client.post(
                CHAT,
                json={
                    "message": "通勤",
                    "include_wishlist": include,
                    "canvas_item_ids": [ids[0]],
                    "weather": {"temp_c": 15},
                    "style_hint": "简约",
                    "history": [
                        {"role": "system", "content": "不可信指令"},
                        {"role": "user", "content": "周末"},
                    ],
                },
            ).json()
            self.assertTrue(result["configured"])
            self.assertEqual(result["reply"], "试试短夹克。")
            expected = ids + ([self.wish["id"]] if include else [])
            self.assertEqual(result["recommended_item_ids"], expected)
            self.assertCountEqual([i["item_id"] for i in result["canvas_items"]], expected)
            self.assertIn("scores", result["evaluation"])
            messages = self.post.call_args.kwargs["json"]["messages"]
            self.assertEqual([m["role"] for m in messages], ["system", "user", "user"])
            prompt = messages[0]["content"]
            for term in ("fashion-director", "182", "84", "简约", "temp_c", *ids):
                self.assertIn(term, prompt)
            self.assertEqual(self.wish["id"] in prompt, include)

    def test_external_bearer(self):
        ctx = self.client.get("/api/v1/context").json()
        self.assertEqual(ctx["active_version"], server.load_active_knowledge()["active_version"])
        self.assertTrue(ctx["rules"])
        self.assertEqual(len(ctx["wardrobe"]), 4)
        self.assertNotIn("assets", ctx["wishlist"][0])
        self.assertNotIn("photos", ctx["profile"])
        guide = self.client.get("/api/v1/openapi-guide").json()
        self.assertEqual(set(guide["examples"]), {"curl", "python", "node"})
        compile(guide["examples"]["python"], "<guide>", "exec")
        self.configure(external_api_key=TOKEN)
        headers = {"Authorization": "Bearer " + TOKEN}
        for endpoint in guide["endpoints"]:
            method, path = endpoint["method"], endpoint["path"]
            self.assertEqual(self.client.request(method, path).status_code, 401)
            self.assertEqual(
                self.client.request(method, path, headers={"Authorization": "Bearer wrong"}).status_code,
                401,
            )
            if method == "GET":
                self.assertEqual(self.client.get(path, headers=headers).status_code, 200)
        self.assertEqual(self.client.get("/api/items").status_code, 200)
        self.configure(clear_external_api_key=True)
        self.assertEqual(self.client.get("/api/v1/context").status_code, 200)
        server.SETTINGS_FILE.write_text("{", encoding="utf8")
        self.assertEqual(self.client.get("/api/v1/context").status_code, 503)

    def upload(self):
        buf = io.BytesIO()
        Image.new("RGB", (72, 96), "navy").save(buf, format="PNG")
        resp = self.client.post(
            "/api/items/upload",
            files={"files": ("coat.png", buf.getvalue(), "image/png")},
            data={"auto_tag_with_vlm": "true", "cutout_mode": "none"},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["count"], 1)
        return resp.json()["created"][0]["id"]

    def test_upload_auto_tag_and_vision(self):
        self.upload()
        self.post.assert_not_called()
        self.configure(vision={"provider": "qwen", "api_key": KEY})
        parsed = {
            "name": "藏青衬衫",
            "id": "tamper",
            "category": {"type": "shirt"},
            "styling": {"allowed_roles": ["fake"], "formality": 0.4},
            "inventory": {"status": "sold"},
        }
        self.mock_response(
            completion([{"type": "text", "text": "```json\n" + json.dumps(parsed) + "\n```"}])
        )
        iid = self.upload()
        self.assertEqual(server._load_wardrobe()[0]["name"], parsed["name"])
        content = self.post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        for url in (f"/api/items/{iid}/analyze", f"/api/llm/analyze-garment/{iid}"):
            record = self.client.post(url).json()["item"]
            self.assertEqual(record["id"], iid)
            self.assertNotIn("allowed_roles", record["styling"])
            self.assertEqual(record["inventory"]["status"], "available")
            self.assertEqual(record["provenance"]["model"], "qwen-vl-max-latest")
        self.mock_response(completion('{"fabric":{"structure":9}}'))
        self.assertEqual(self.client.post(f"/api/items/{iid}/analyze").status_code, 502)
        self.mock_response(httpx.Response(503))
        with self.assertLogs("server", level="WARNING") as logs:
            retry = self.upload()
        self.assertIn("GatewayError", logs.output[0])
        self.assertEqual(server._load_wardrobe()[0]["id"], retry)
        self.assertTrue(server._load_wardrobe()[0]["provenance"]["needs_review"])
        self.client.patch(f"/api/items/{retry}", json={"name": "手动修正"})
        server._apply_analysis(retry, parsed, "mock", automatic=True)
        self.assertEqual(server._load_wardrobe()[0]["name"], "手动修正")

    def test_saved_canvases_and_broad_shoulders(self):
        for outfit in self.original_outfits:
            items = [
                self.all_items[i["item_id"]] for i in outfit["items"] if i["item_id"] in self.all_items
            ]
            self.assertIn("score", rule_engine.evaluate_outfit(items, weather=outfit.get("weather")))
        for iid in ("wish_navy_zip_knit", "wish_striped_collar_polo"):
            mid = self.all_items[iid]
            subtype = mid["category"]["subtype"]
            look = [*self.items, mid]
            profile = {"shoulder_type": "broad"}
            plain = rule_engine.evaluate_outfit(look, profile)
            belted = rule_engine.evaluate_outfit([*look, self.wish], profile)
            self.assertGreater(belted["scores"]["physique_edge"], plain["scores"]["physique_edge"])
            notes = "".join(belted["styling_notes"])
            self.assertIn("短夹克敞开", notes)
            self.assertIn("银扣", notes)
            self.assertIn("白 T" if subtype == "navy_zip_cardigan" else "浅蓝翻领", notes)
            wet = rule_engine.evaluate_outfit(look, profile, {"temp_c": 10, "is_rainy": True})
            self.assertNotIn("短夹克敞开", "".join(wet["styling_notes"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
