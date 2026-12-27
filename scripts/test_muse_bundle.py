"""Acceptance tests for the default, photo-opt-out pair. Run after build_muse_bundle.py."""
import base64
import hashlib
from io import BytesIO
from itertools import combinations
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
import tempfile
import sys
import zipfile

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "exports/muse-pack"
DEMO = PACK / "public-demo"
PRIVATE = PACK / "private"
UNSAFE = re.compile(
    r"\.(?:mp4|mov|webm|avi|mkv|m4v)\b|transcript_raw|(?:https?|file|ftp)://|"
    r"source_attachment|local_dir|[a-z]:[/\\]|api[_ -]?key|sk-[\w-]{12,}|"
    r"personal[/\\]photos|face_portrait|full_body|bearer\s+[\w.-]{8,}", re.I)
LEAK = re.compile(
    r"南通|182|84|personal[/_]|height_cm|weight_kg|shoulder_cm|chest_cm|waist_cm|hip_cm|thigh_cm|"
    r"glasses_hair|item_u\d+|private_only|real_image_private|video_00\d|data:image|/users/", re.I)


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def walk(value):
    yield value
    if isinstance(value, list):
        for v in value:
            yield from walk(v)
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from walk(v)


class TestMuseBundle(unittest.TestCase):
    def test_archives_match_directories(self):
        for folder, scope in ((DEMO, "public"), (PRIVATE, "private")):
            files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
            with zipfile.ZipFile(PACK / f"fitforge-muse-{scope}.zip") as archive:
                self.assertIsNone(archive.testzip())
                self.assertCountEqual(archive.namelist(), list(files))
                for name, path in files.items():
                    self.assertIn(path.suffix, {".md", ".json", ".jpg", ".png"})
                    self.assertEqual(sha(archive.read(name)), sha(path.read_bytes()), name)
            master = read(folder / "muse_master_bundle.json")
            self.assertEqual(master["version"], "2.0.0")
            self.assertEqual(master["scope"], scope)
            self.assertEqual(master["media_policy"], {"images_only": True, "allow_video": False})
            self.assertEqual(set(master["files"].values()) | {"muse_master_bundle.json"},
                             {p for p in files if not p.startswith("images/")})
            for key, part in (("capabilities", "capabilities_manifest"), ("aesthetic_skill", "aesthetic_skill_v2"), ("atlas", "visual_aesthetic_atlas")):
                self.assertEqual(master[key], read(folder / f"{part}.json"))
            self.assertEqual(master["rules"], read(folder / "rules.json")["rules"])

    def test_aesthetic_skill_v2_included(self):
        for folder in (DEMO, PRIVATE):
            master = read(folder / "muse_master_bundle.json")
            sk = master["aesthetic_skill"]
            self.assertEqual(sk["name"], "fashion-director")
            self.assertEqual(sk["version"], "2.0.0")
            self.assertIn("穿衣总指挥 · v2.0.0", sk["entry_skill_md"])
            self.assertEqual(len(sk["grammar_docs"]), 5)
            self.assertEqual(set(sk["critic_prompts"]), {"perceive", "critique", "selfcheck"})
            self.assertEqual(set(sk["archetype_guides"]), {"broad-athletic", "slim-clean", "retro-stocky"})
            self.assertIn("fatal_codes", sk["grammar_spec"]["visual_critic"])
            self.assertIn("banned_words", sk["grammar_spec"]["visual_critic"])
        compact_doc = read(PRIVATE / "muse_inline_compact.json")
        self.assertEqual(compact_doc["aesthetic_skill"]["version"], "2.0.0")
        self.assertEqual(len(compact_doc["aesthetic_skill"]["grammar_docs"]), 5)
        self.assertGreaterEqual(len(compact_doc["saved_outfits"]), 1)

    def test_no_forbidden_text(self):
        for folder in (DEMO, PRIVATE):
            for path in folder.rglob("*"):
                name = path.relative_to(folder).as_posix()
                self.assertNotRegex(name, UNSAFE)
                if path.suffix not in {".md", ".json"}:
                    continue
                text = path.read_text("utf8")
                self.assertIsNone(UNSAFE.search(text), name)
                if folder == DEMO:
                    self.assertIsNone(LEAK.search(text), name)
                if path.suffix == ".json":
                    for value in walk(json.loads(text)):
                        if not isinstance(value, (str, int, float)):
                            continue
                        self.assertIsNone(UNSAFE.search(str(value)), name)
                        if isinstance(value, float) and 0 <= value <= 1:
                            continue
                        if folder == DEMO and not re.fullmatch(r"[a-f0-9]{64}|#[a-fA-F0-9]{6}", str(value)):
                            self.assertIsNone(LEAK.search(str(value)), name)

    def test_references_and_checksums(self):
        for folder in (DEMO, PRIVATE):
            images = {p.relative_to(folder).as_posix() for p in (folder / "images").rglob("*") if p.is_file()}
            hashes = {}
            for name in images:
                blob = (folder / name).read_bytes()
                hashes[name] = sha(blob)
                with Image.open(BytesIO(blob)) as im:
                    im.load()
                    self.assertEqual(im.format, {".jpg": "JPEG", ".png": "PNG"}[Path(name).suffix])
                    self.assertFalse(im.getexif())
                    self.assertFalse(getattr(im, "is_animated", False))
                    if name.startswith("images/garments/"):
                        self.assertEqual(im.getextrema()[3], (0, 255))
            for path in folder.glob("*.json"):
                seen = set()
                for node in walk(read(path)):
                    if isinstance(node, dict) and "image" in node:
                        ref = node["image"]
                        self.assertEqual(hashes[ref], node["sha256"], ref)
                        seen.add(ref)
                    if isinstance(node, str) and node.startswith("images/"):
                        self.assertIn(node, images)
                if path.name == "muse_master_bundle.json":
                    self.assertSetEqual(seen, images)
            report = read(folder / "validation_report.json")
            self.assertEqual(report["decoded"], len(images))
            self.assertEqual(report["sha256_verified"], len(images))
            self.assertTrue(report["ok"])

    def test_demo_allowlist(self):
        master = read(DEMO / "muse_master_bundle.json")
        self.assertEqual(len(master["profiles"]), 3)
        self.assertTrue(all(p["fictional"] for p in master["profiles"]))
        self.assertEqual(master["wardrobe"], read(DEMO / "demo_wardrobe.json"))
        self.assertEqual(len(master["wardrobe"]), 16)
        self.assertEqual(master["rights"], read(DEMO / "rights_manifest.json"))
        self.assertFalse(any(i["is_real_photo"] for i in master["wardrobe"]))
        for item in master["wardrobe"]:
            self.assertEqual(item["image"], f"images/garments/{item['id']}.png")
            with Image.open(ROOT / "data/wishlist_assets" / item["id"] / "cutout.png") as source:
                with Image.open(DEMO / item["image"]) as output:
                    self.assertEqual(sha(source.convert("RGBA").tobytes()), sha(output.tobytes()))
        for kind in ("cards", "anti_patterns"):
            source = ROOT / f"knowledge/anatomy/v2.0.0/{kind}.jsonl"
            expected = {}
            if source.exists():
                for line in source.read_text("utf-8-sig").splitlines():
                    if line.strip() and (row := json.loads(line))["distribution"] == "public_safe":
                        expected[row["card_id"]] = row["color_logic"]
            self.assertEqual(expected, {row["card_id"]: row["color_logic"] for row in master["atlas"][kind]})
            for row in master["atlas"][kind]:
                self.assertIn(row["license"], {"redrawn", "owned"})
                self.assertEqual(row["distribution"], "public_safe")
                if row.get("image_status") == "pending":
                    self.assertFalse((source.parent / "diagrams" / (row["card_id"] + "_diagram.png")).exists())
                    self.assertNotIn("image", row)
                else:
                    self.assertTrue(row["image"].startswith("images/diagrams/"))
        self.assertEqual({p.parent.name for p in (DEMO / "images").rglob("*.png")} - {"garments", "diagrams"}, set())
        self.assertFalse(list(DEMO.rglob("*.jpg")))

    def test_active_rules_and_capabilities(self):
        active = read(ROOT / "knowledge/active.json")
        ids = set()
        for domain in active["domains"]:
            path = ROOT / active["rules_dir"] / f"{domain}.yaml"
            ids.update(r["id"] for r in yaml.safe_load(path.read_text("utf-8-sig"))["rules"]
                       if r["status"] not in {"retired", "deprecated", "disabled", "inactive"})
        for folder in (DEMO, PRIVATE):
            master = read(folder / "muse_master_bundle.json")
            self.assertSetEqual({r["id"] for r in master["rules"]}, ids)
            caps = master["capabilities"]
            self.assertEqual({r["path"].split("/")[-1] for r in caps["api_v1"]},
                             set("chat context wardrobe wishlist openapi-guide evaluate recommend".split()))
            self.assertEqual(len(caps["api_v2"]), 18)
            self.assertEqual({t["name"] for t in caps["fastmcp"]["tools"] if t["description"]},
                             set("get_wardrobe get_today_context retrieve_visual_references suggest_outfit "
                                 "critique_outfit preview_outfit_repair record_wear record_feedback".split()))

    def test_private_inventory_and_opt_out(self):
        master = read(PRIVATE / "muse_master_bundle.json")
        profile = read(PRIVATE / "personal_dossier.json")
        self.assertEqual(profile, master["personal_dossier"])
        self.assertNotIn("photos", profile)
        self.assertFalse((PRIVATE / "images/portraits").exists())
        self.assertEqual([profile[k] for k in "height_cm weight_kg shoulder_cm chest_cm waist_cm hip_cm thigh_cm contrast".split()],
                         [182, 84, 56, 104, 88, 103, 63, "high"])
        for kind, count in (("wardrobe", 24), ("wishlist", 15)):
            items = read(PRIVATE / f"{kind}_catalog.json")
            self.assertEqual(master[kind], items)
            self.assertEqual(len(items), count)
            sources = {item["id"]: item for item in read(ROOT / f"data/{kind}.json")}
            self.assertCountEqual([i["id"] for i in items], list(sources))
            for item in items:
                self.assertEqual(item["is_wishlist"], kind == "wishlist")
                self.assertEqual(item["is_real_photo"], sources[item["id"]]["assets"]["cutout_mode"]
                                 not in {"illustration", "template"})
                self.assertTrue(item["image"].startswith(f"images/{kind}/"))

    def test_curated_photos(self):
        photos = read(PRIVATE / "visual_aesthetic_atlas.json")["photos"]
        self.assertTrue(35 <= len(photos) <= 55)
        self.assertEqual(len(photos), len(list((PRIVATE / "images/atlas").glob("*.jpg"))))
        self.assertEqual({p["case_id"][:4] for p in photos}, {f"V{i:03}" for i in range(1, 6)})
        self.assertEqual({p["source_kind"] for p in photos}, {"photos", "detail_frames", "frames"})
        self.assertEqual({p["role"] for p in photos}, {"example", "counterexample", "detail"})
        for a, b in combinations(photos, 2):
            self.assertGreaterEqual((int(a["dhash64"], 16) ^ int(b["dhash64"], 16)).bit_count(), 10)
            if a["case_id"][:4] == b["case_id"][:4] and None not in (a["seconds"], b["seconds"]):
                self.assertGreater(abs(a["seconds"] - b["seconds"]), 2)

    def test_photo_switch_and_guard(self):
        # Synthetic inputs exercise opt-in without reading the owner's images.
        with patch.object(sys, "dont_write_bytecode", True), patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import build_muse_bundle as build
        with tempfile.TemporaryDirectory(dir=PACK, prefix=".build-") as temp:
            folder = Path(temp)
            stub = folder / "placeholder.png"
            Image.new("RGB", (16, 16), "blue").save(stub)
            with patch.object(build, "inside", return_value=stub) as resolve:
                self.assertNotIn("photos", build.dossier(folder, False))
                resolve.assert_not_called()
                profile = build.dossier(folder, True)
            self.assertEqual(set(profile["photos"]), {"full_body", "face_portrait"})
            build.write_json(folder, "profile", profile)
            for obj in profile["photos"].values():
                self.assertEqual(sha((folder / obj["image"]).read_bytes()), obj["sha256"])
            with self.assertRaises(ValueError):
                build.guard(profile, True)
            for invalid in ["https://example.org/clip", "file.mov", "C:/Users/name", "source_attachment", "api_key"]:
                with self.assertRaises(ValueError):
                    build.guard({"nested": [invalid]}, False)

    def test_inline_compact(self):
        doc = read(PRIVATE / "muse_inline_compact.json")
        refs = read(PRIVATE / "visual_aesthetic_atlas.json")["photos"]
        self.assertEqual([p["id"] for p in doc["atlas"]], [p["id"] for p in refs[:12]])
        self.assertTrue(doc["wardrobe_thumbnails"])
        self.assertNotIn("photos", doc["personal_dossier"])
        for row in doc["atlas"] + doc["wardrobe_thumbnails"]:
            prefix, encoded = row["data_url"].split(",", 1)
            self.assertEqual(prefix, "data:image/webp;base64")
            blob = base64.b64decode(encoded, validate=True)
            self.assertEqual(sha(blob), row["sha256"])
            with Image.open(BytesIO(blob), formats=("WEBP",)) as im:
                im.load()
                self.assertFalse(im.getexif())
                self.assertFalse(im.is_animated)


if __name__ == "__main__":
    unittest.main(verbosity=2)

