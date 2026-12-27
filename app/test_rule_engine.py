"""Run with the app/start.bat dependencies and python app/test_rule_engine.py."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from PIL import Image

import rule_engine as engine
import server

ROOT = engine.PROJECT_ROOT
WARDROBE = server._load_wardrobe()
WISHES = server._load_wishlist()
ITEMS = {i["id"]: i for i in WARDROBE + WISHES}
U = {int(i["id"][6:8]): i for i in WARDROBE if i["id"].startswith("item_u")}
PROFILE = json.loads(server.PROFILE_FILE.read_text("utf8"))
SUN = {"temp_c": 15, "weather_code": 0, "is_rainy": False}


def status(result, rule):
    return next(f["status"] for f in result["findings"] if f["rule_id"] == rule)


class EngineTests(unittest.TestCase):
    def test_closet_and_art(self):
        self.assertEqual(len(U), 23)
        self.assertTrue(WISHES)
        self.assertTrue({i["id"] for i in WARDROBE}.isdisjoint(i["id"] for i in WISHES))
        for i in ITEMS.values():
            self.assertIn(i["fabric"]["thermal_level"], range(1, 6))
            self.assertIsInstance(i["styling"]["is_student_prone"], bool)
        for n, colors in {
            1: ["#1C2638"],
            3: ["#1C2638", "#EBE8E0", "#7C553B"],
            7: ["#5E665C"],
            19: ["#982C4B"],
            23: ["#3F2C22", "#7D7772"],
        }.items():
            a = U[n]["appearance"]
            self.assertEqual(a["semantic_color"], a["palette"][0]["name"])
            self.assertEqual([s["hex"] for s in a["palette"]], colors)
        for item in WISHES:
            self.assertTrue(item["is_wishlist"])
            self.assertTrue(set(item["wishlist_meta"]["recommended_pair_ids"]) <= ITEMS.keys())
            for file in ("cutout.png", "thumb.png"):
                with Image.open(server.WISHLIST_MEDIA_DIR / item["id"] / file) as img:
                    self.assertEqual(img.mode, "RGBA")
                    self.assertEqual(img.getchannel("A").getextrema(), (0, 255))
                    self.assertEqual(img.getpixel((0, 0))[3], 0)
                    self.assertEqual(img.size, (600, 750))

    def test_anchors_and_bags(self):
        sixth = dict(U[15], id="sixth_shoe")
        self.assertEqual(len(ITEMS), len(WARDROBE) + len(WISHES))
        for item in [*ITEMS.values(), sixth]:
            recs = engine.recommend_outfits(
                WARDROBE + ([sixth] if item is sixth else []),
                anchor_item_id=item["id"],
                weather=SUN,
                profile=PROFILE,
                wishlist=WISHES,
            )
            self.assertTrue(recs, item["id"])
            for rec in recs:
                self.assertIn(item["id"], rec["item_ids"])
                if item.get("is_wishlist"):
                    self.assertEqual(rec["tier"], "wishlist_delta")
        bags = engine.recommend_outfits(
            WARDROBE,
            need_bag=True,
            weather=SUN,
            include_wishlist=False,
            wishlist=WISHES,
        )
        self.assertEqual(len(bags), 3)
        self.assertTrue(all(U[12]["id"] in r["item_ids"] and not r["wishlist_ids"] for r in bags))

    def test_tonal_and_accent_looks(self):
        for temp, ids, rule, detail in (
            (
                10,
                [23, "caramel_knit", 20, "ecru_jeans", "brown_derby"],
                "T06",
                "焦糖棕",
            ),
            (0, [13, 22, 21, 9, 15, "cobalt_scarf"], "T08", "钴蓝"),
            (12, [19, "burgundy_mockneck", 9, 15], "T06", "暗酒红"),
            (
                12,
                [1, "plaid_shirt", 20, "ecru_jeans", "brown_derby"],
                "T06",
                "格纹衬衫",
            ),
        ):
            with self.subTest(ids=ids):
                items = [U[n] if isinstance(n, int) else ITEMS["wish_" + n] for n in ids]
                result = engine.evaluate_outfit(items, PROFILE, {"temp_c": temp})
                self.assertEqual(status(result, rule), "pass")
                self.assertEqual(status(result, "W01"), "pass")
                self.assertGreaterEqual(result["score"], 90)
                matches = [f for f in result["findings"] if f["rule_id"] == rule]
                self.assertEqual(len(matches), 1)
                self.assertIn(detail, matches[0]["detail"])
                self.assertFalse(any(f["status"] == "warn" for f in result["findings"]))

    def test_bridge_adjacency_and_accent_boundaries(self):
        def rules(items):
            return [f["rule_id"] for f in engine.evaluate_outfit(items, PROFILE)["findings"]]

        self.assertNotIn("T06", rules([U[13], ITEMS["wish_burgundy_mockneck"], U[21], U[9], U[15]]))
        self.assertNotIn("T06", rules([U[13], dict(U[21], fabric=U[13]["fabric"]), U[9], U[15]]))
        self.assertIn("T06", rules([U[13], U[4], U[21], U[9], U[15]]))
        for item in ("wish_burgundy_mockneck", "wish_plaid_shirt", "wish_petrol_knit"):
            self.assertIn("T08", rules([U[13], ITEMS[item], U[9], U[15]]))
        scarf = ITEMS["wish_cobalt_scarf"]
        for items in (
            [U[13], U[21], U[6]],
            [U[19], U[21], U[9]],
            [U[13], ITEMS["wish_plaid_shirt"], U[9]],
        ):
            self.assertNotIn("T08", rules([*items, U[15], scarf]))
        self.assertNotIn("T08", rules([U[13], U[22], U[21], U[9], U[15]]))

    def test_safe_route_allows_light_three_layers(self):
        pool = [U[n] for n in (1, 3, 20, 8, 16)]
        for temp in (10, 12, 15):
            safe = engine.recommend_outfits(
                pool,
                anchor_item_id=U[1]["id"],
                profile=PROFILE,
                weather={"temp_c": temp},
            )[0]
            self.assertEqual(safe["tier"], "safe")
            self.assertEqual(set(safe["item_ids"]), {i["id"] for i in pool})
            self.assertEqual(status(safe["evaluation"], "T06"), "pass")
            self.assertEqual(status(safe["evaluation"], "W01"), "pass")
        self.assertEqual(status(engine.evaluate_outfit(pool, PROFILE, {"temp_c": 25}), "W01"), "warn")

    def test_accessory_slots(self):
        scarf, belt = ITEMS["wish_cobalt_scarf"], ITEMS["wish_brown_belt"]
        for order in ([scarf, belt], [belt, scarf]):
            items = [U[13], U[21], U[8], U[15], *order]
            positions = {
                i["item_id"]: (i["x"], i["y"], i["scale"], i["z"]) for i in engine.auto_place_items(items)
            }
            self.assertEqual(positions[scarf["id"]], (0.78, 0.19, 0.46, 520))
            self.assertEqual(positions[belt["id"]], (0.20, 0.54, 0.38, 480))
            result = engine.evaluate_outfit(items, PROFILE)
            self.assertEqual(status(result, "T08"), "pass")
            for word in ("围巾", "带扣"):
                self.assertIn(word, "".join(result["styling_notes"]))

    def test_wishlist_routes_by_temperature(self):
        for anchor, temp, wishes in (
            *((13, t, ["cobalt_scarf"]) for t in range(7)),
            (14, 4, ["cobalt_scarf"]),
            (23, 10, ["caramel_knit", "ecru_jeans"]),
            (19, 12, ["burgundy_mockneck"]),
            (1, 12, ["plaid_shirt"]),
        ):
            with self.subTest(anchor=anchor, temp=temp):
                routes = engine.recommend_outfits(
                    WARDROBE,
                    anchor_item_id=U[anchor]["id"],
                    profile=PROFILE,
                    weather=dict(SUN, temp_c=temp),
                    wishlist=WISHES,
                )
                delta = next(r for r in routes if r["tier"] == "wishlist_delta")
                self.assertTrue(
                    {"wish_" + i for i in wishes} <= set(delta["item_ids"]),
                    delta["item_ids"],
                )
                self.assertGreaterEqual(delta["score"], 90)
                self.assertEqual(
                    status(delta["evaluation"], "T08" if anchor in (13, 14) else "T06"),
                    "pass",
                )
                if anchor in (13, 14):
                    self.assertEqual(delta["wishlist_ids"], ["wish_cobalt_scarf"])

    def test_layers_and_zero_degree(self):
        for layers, roles in [
            ([22, 3], ["outerwear", "top"]),
            ([3, 1, 22], ["top", "outerwear", "mid_layer"]),
            ([21, 3], ["top", "mid_layer"]),
        ]:
            placed = engine.auto_place_items([U[i] for i in layers])
            self.assertEqual([i["role"] for i in placed], roles)
        for temp in (10, 15, 18):
            result = engine.evaluate_outfit([U[i] for i in (22, 3, 7, 16)], PROFILE, {"temp_c": temp})
            self.assertEqual(status(result, "W01"), "pass")
            self.assertTrue(any(f["rule_id"] == "V03" and "条纹" in f["title"] for f in result["findings"]))
        cold = deepcopy([U[i] for i in (1, 3, 21, 7, 16)])
        for item in cold[:3]:
            item["fabric"]["thermal_level"] = 2
        result = engine.evaluate_outfit(cold, PROFILE, {"temp_c": 6, "feels_like_c": 0})
        self.assertEqual(status(result, "W01"), "warn")
        self.assertLessEqual(result["score"], 84)
        self.assertLess(result["scores"]["wearability"], 60)
        wet = engine.evaluate_outfit(cold, PROFILE, {"temp_c": 0, "is_rainy": True})
        self.assertGreaterEqual(sum(f["status"] == "warn" for f in wet["findings"]), 2)
        self.assertLessEqual(wet["score"], 76)

    def test_exception_and_rollback(self):
        # Exercise the pre-purchase exception without changing the live inventory.
        jeans = dict(ITEMS["wish_ecru_jeans"], is_wishlist=True)
        look = [U[19], U[21], jeans, U[15]]
        result = engine.evaluate_outfit(look, PROFILE, SUN)
        self.assertEqual(status(result, "T04"), "pass")
        hidden_tee = [U[19], ITEMS["wish_burgundy_mockneck"], U[21], jeans, U[15]]
        self.assertEqual(status(engine.evaluate_outfit(hidden_tee, PROFILE, SUN), "T04"), "warn")
        self.assertEqual(result["wishlist_delta"]["wishlist_items"][0]["id"], jeans["id"])
        for weather in (dict(SUN, is_rainy=True), dict(SUN, weather_code=3), None):
            self.assertEqual(status(engine.evaluate_outfit(look, PROFILE, weather), "T04"), "warn")
        for idx, other in [
            (1, U[20]),
            (2, U[6]),
            (3, U[11]),
            (2, dict(jeans, appearance=dict(jeans["appearance"], pattern="striped"))),
        ]:
            changed = look.copy()
            changed[idx] = other
            self.assertEqual(status(engine.evaluate_outfit(changed, PROFILE, SUN), "T04"), "warn")
        self.assertEqual(
            status(engine.evaluate_outfit(look, dict(PROFILE, contrast="low"), SUN), "T04"),
            "warn",
        )
        with patch.object(engine, "ACTIVE_JSON", ROOT / "knowledge/releases/v1.1.0/active.json"):
            old = engine.evaluate_outfit(look, PROFILE, SUN)
            self.assertEqual(old["version"], "1.1.0")
            self.assertEqual(status(old, "T04"), "warn")

    def test_saved_looks(self):
        # The original six examples have fixed weather and layer expectations.
        saved = [o for o in server._load_outfits() if o["id"].startswith("outfit_v120_")]
        self.assertEqual(len(saved), 6)
        scores = []
        triples = []
        for outfit in saved:
            items = [ITEMS[x["item_id"]] for x in outfit["items"]]
            self.assertEqual(U[12] in items, outfit["occasion"] == "office")
            result = engine.evaluate_outfit(items, PROFILE, outfit["weather"])
            self.assertIsNone(result["wishlist_delta"])
            self.assertFalse(any(f["status"] == "warn" for f in result["findings"]))
            self.assertTrue(35 <= result["score"] <= 96)
            scores.append(result["score"])
            if sum(i["role"] in engine.UPPER for i in outfit["items"]) == 3:
                self.assertEqual(status(result, "T06"), "pass")
                triples.append([i["id"] for i in items])
        self.assertCountEqual(
            triples,
            [[U[n]["id"] for n in ns] for ns in [(13, 22, 21, 9, 15), (1, 3, 20, 8, 16)]],
        )
        self.assertGreaterEqual(len(set(scores)), 4)
        self.assertGreaterEqual(max(scores) - min(scores), 5)
        print("Saved scores", scores)
        dark = [U[n] for n in (13, 22, 21, 9, 15)]
        high = engine.evaluate_outfit(dark, PROFILE, {"temp_c": 0})
        normal = engine.evaluate_outfit(dark, dict(PROFILE, contrast="medium"), {"temp_c": 0})
        self.assertEqual(status(high, "FACE"), "pass")
        self.assertGreater(high["scores"]["physique_edge"], normal["scores"]["physique_edge"])

    def test_api(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.multiple(
                server,
                SETTINGS_FILE=Path(tmp) / "settings.json",
                WARDROBE_FILE=Path(tmp) / "w.json",
                WISHLIST_FILE=Path(tmp) / "wish.json",
                OUTFITS_FILE=Path(tmp) / "o.json",
            ),
            TestClient(server.app) as client,
        ):
            for target in ("wardrobe", "wishlist", "outfits"):
                path = getattr(server, target.upper() + "_FILE")
                path.write_bytes((ROOT / "data" / (target + ".json")).read_bytes())
            self.assertEqual(client.get("/api/health").json()["wishlist_count"], len(WISHES))
            self.assertEqual(client.get("/api/wishlist").json()["count"], len(WISHES))
            for wish in WISHES:
                for key in ("cutout", "thumbnail"):
                    self.assertEqual(client.get(wish["assets"][key]).status_code, 200)
            recs = client.post("/api/outfits/recommend", json={"weather": SUN}).json()["recommendations"]
            self.assertEqual([r["tier"] for r in recs], list(engine.ROUTES))
            print("Routes", [(r["tier"], r["score"], r["item_ids"]) for r in recs])
            self.assertEqual(len({frozenset(r["item_ids"]) for r in recs}), 4)
            for n, rec in enumerate(recs):
                self.assertNotIn(U[12]["id"], rec["item_ids"])
                self.assertEqual(set(rec["scores"]), {"wearability", "cohesion", "physique_edge"})
                self.assertTrue(rec["styling_notes"])
                self.assertEqual(bool(rec["wishlist_delta"]), n == 3)
                self.assertIn(len(rec["wishlist_ids"]), (1, 2) if n == 3 else (0,))
                data = {"item_ids": rec["item_ids"], "weather": SUN}
                self.assertEqual(
                    client.post("/api/outfits/auto-layout", json=data).json()["items"],
                    rec["items"],
                )
                self.assertEqual(
                    client.post("/api/outfits/evaluate", json=data).json(),
                    rec["evaluation"],
                )
            oid = server._load_outfits()[0]["id"]
            feedback = {"comfort": 4, "notes": "试坐无拉扯"}
            url = f"/api/outfits/{oid}/feedback"
            self.assertEqual(client.post(url, json=feedback).status_code, 200)
            self.assertEqual(server._load_outfits()[0]["feedback"], feedback)
            self.assertEqual(client.post(url, json={"feedback": "合适"}).status_code, 200)
            self.assertEqual(len(server._load_outfits()[0]["feedback_history"]), 2)
            self.assertEqual(
                client.post("/api/outfits/missing/feedback", json=feedback).status_code,
                404,
            )
            iid = WISHES[0]["id"]
            path = f"/api/wishlist/{iid}/promote"
            promotion = client.post(path).json()
            self.assertEqual(
                (promotion["wardrobe_count"], promotion["wishlist_count"]),
                (len(WARDROBE) + 1, len(WISHES) - 1),
            )
            self.assertFalse(promotion["promoted"]["is_wishlist"])
            self.assertEqual(client.post(path).status_code, 404)
            self.assertIsNone(
                client.post("/api/outfits/evaluate", json={"item_ids": [iid]}).json()["wishlist_delta"]
            )
            self.assertEqual(client.get("/api/health").json()["wishlist_count"], len(WISHES) - 1)
            self.assertEqual(client.get(promotion["promoted"]["assets"]["cutout"]).status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
