"""Validate the active release or a proposed pointer. Python 3.9+, no dependencies."""
import argparse
import hashlib
import json
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BASE_DOMAINS = {"layering", "tonal-color", "volume-fabric"}
CREATORS = {"video_001": "@怡宝", "video_002": "@卡Q因",
            "video_003": "@馒馒又头头", "video_004": "@馒馒又头头",
            "video_005": "@黄景瑜"}
HISTORY = {"1.0.0": (None, 1), "1.1.0": ("1.0.0", 4),
           "1.2.0": ("1.1.0", 4), "1.3.0": ("1.2.0", 5), "2.0.0": ("1.3.0", 5)}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = {}
    for key, value in pairs:
        check(key not in obj, f"duplicate key: {key}")
        obj[key] = value
    return obj


def parse(raw, where):
    try:
        obj = json.loads(raw, object_pairs_hook=unique)
    except ValueError as exc:
        raise ValueError(f"{where}: {exc}") from exc
    check(isinstance(obj, dict), f"{where}: expected object")
    return obj


def read(path):
    return parse(path.read_text(encoding="utf-8-sig"), path)


def fields(obj, strings, lists, where):
    check(isinstance(obj, dict), f"{where}: expected object")
    for key in strings.split() + lists.split():
        value = obj.get(key)
        values = value if key in lists.split() else [value]
        check(isinstance(values, list) and values and
              all(isinstance(s, str) and s.strip() for s in values),
              f"{where}: invalid {key}")


def seconds(stamp):
    check(isinstance(stamp, str) and re.fullmatch(r"\d{2,}:[0-5]\d", stamp),
          f"invalid MM:SS {stamp!r}")
    m, s = stamp.split(":")
    return int(m) * 60 + int(s)


def asset(base, rel, folder):
    check(isinstance(rel, str) and re.fullmatch(folder + r"/[^/\\:]+\.jpg", rel),
          f"{base}: invalid {folder} path {rel}")
    path = base / rel
    check(path.resolve().parent == (base / folder).resolve() and path.is_file(),
          f"missing asset: {path}")
    with path.open("rb") as image:
        check(image.read(2) == b"\xff\xd8", f"invalid JPEG: {path}")
        image.seek(-2, 2)
        check(image.read(2) == b"\xff\xd9", f"truncated JPEG: {path}")


def inventory(base, manifest, duration):
    frames = {}
    times = []
    for i, frame in enumerate(manifest["frames"]):
        rel, stamp = frame["file"], frame["timestamp"]
        t = seconds(stamp)
        check(i == frame["index"] and rel not in frames and t <= duration and
              (not times or t > seconds(times[-1])) and abs(t - frame["seconds"]) <= 0.51,
              f"{base}: invalid frame {i}")
        asset(base, rel, "frames")
        frames[rel] = t
        times.append(stamp)
    check(frames and len(frames) == manifest["total_frames_extracted"], f"{base}: frame count")
    sheets = manifest["contact_sheets"]
    check(len(sheets) == manifest["total_contact_sheets"] and
          len({s["sheet"] for s in sheets}) == len(sheets), f"{base}: sheet count")
    offset = 0
    for sheet in sheets:
        asset(base, sheet["sheet"], "contact_sheets")
        indices = sheet["frame_indices"]
        end = offset + len(indices)
        check(indices and end <= len(times) and indices == list(range(offset, end)) and
              (sheet["start"], sheet["end"]) == (times[offset], times[end-1]),
              f"{base}: sheet mismatch at frame {offset}")
        offset = end
    check(offset == len(frames), f"{base}: incomplete contact sheets")
    return frames


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def visual_inventory(base, manifest, frames, source):
    """Keep supplemental shots and stills distinct from the 1 Hz timeline."""
    check(manifest["video_path"] == "source.mp4" and
          digest(base / "source.mp4") == manifest["sha256"], "source video hash")
    fps, count = manifest["fps"], manifest["frame_count"]
    check(fps > 0 and count > 0 and manifest["sample_interval_seconds"] == 1 and
          abs(manifest["duration_seconds"] - count / fps) < .001, "video timing")
    sheets = manifest["contact_sheets"]
    check(len(sheets) == 1, "mixed contact sheet count")
    sheet = sheets[0]
    check(digest(base / sheet["sheet"]) == sheet["sha256"], "sheet hash")
    used = set()
    for kind, key in (("frames", None), ("detail_frames", "detail_files"), ("photos", "photo_files")):
        rows = manifest[kind]
        if key:
            check(rows and [r["file"] for r in rows] == sheet[key], f"sheet {key}")
        for index, row in enumerate(rows):
            rel = row["file"]
            if key:
                asset(base, rel, "frames")
            path = source + "/" + rel
            check(not key or path not in frames, f"duplicate {rel}")
            check(digest(base / rel) == row["sha256"], f"hash {rel}")
            if kind == "photos":
                frames[path] = None
                continue
            n = row["frame_no"]
            check(n not in used and 0 <= n < count and
                  (key or n == round(index * fps)) and
                  abs(n / fps - row["seconds"]) <= .00051, f"sample {rel}")
            used.add(n)
            frames[path] = row["seconds"]
    check(len(manifest["frames"]) == len(range(0, count, int(fps))) and
          set(frames) == {source + "/frames/" + p.name for p in (base / "frames").glob("*.jpg")},
          "incomplete mixed inventory")


def visual_case(row, frames, evidence):
    cid = row["case_id"]
    fields(row, "observed evidence_limits", "", cid)
    check(row["caption_times"] == row["caption_quotes"] == [], f"{cid}: visual only")
    refs = row["evidence_frames"]
    check(len(refs) == len(set(refs)) and set(refs) <= frames.keys(), f"{cid}: invalid frame")
    times = [frames[r] for r in refs]
    if row["evidence_kind"] == "photo":
        expected = "+".join(Path(r).stem for r in refs)
        check(all(t is None for t in times), f"{cid}: mixed media")
    else:
        check(row["evidence_kind"] == "visual" and None not in times and times == sorted(times),
              f"{cid}: invalid video samples")
        expected = f"{times[0]:.3f}-{times[-1]:.3f}s"
    check(row["time_range"] == expected, f"{cid}: expected {expected}")
    evidence.update(refs)


def corpus(root, rel, cases, evidence):
    match = re.fullmatch(r"knowledge/corpus/(video_(\d{3,}))_looks\.jsonl", rel)
    check(match, f"invalid corpus path: {rel}")
    video = match[1]
    source = "knowledge/sources/" + video
    base = root / source
    manifest = read(base / "manifest.json")
    duration = seconds(manifest["duration_hms"])
    frames = {source + "/" + name: t for name, t in inventory(base, manifest, duration).items()}
    visual = video == "video_005"
    if visual:
        visual_inventory(base, manifest, frames, source)
    previous = 0
    creator = CREATORS.get(video)
    for number, line in enumerate((root / rel).read_text(encoding="utf-8-sig").splitlines(), 1):
        where = f"{rel}:{number}"
        row = parse(line, where)
        fields(row, "case_id time_range chapter before_problem visual_mechanism",
               "topic_tags after_steps evidence_frames" +
               ("" if visual else " caption_quotes caption_times"), where)
        cid = row["case_id"]
        check(re.fullmatch(f"V{match[2]}-" + r"\d{2,}", cid) and cid not in cases,
              f"{where}: duplicate or mismatched {cid}")
        # The immutable first corpus predates the creator field.
        if video != "video_001" or "creator" in row:
            fields(row, "creator", "", where)
            creator = creator or row["creator"]
            check(row["creator"] == creator, f"{cid}: inconsistent creator")
        cases[cid] = video
        if visual:
            visual_case(row, frames, evidence)
            continue
        start, end = map(seconds, row["time_range"].split("-"))
        check(previous == start < end <= duration, f"{cid}: gap, overlap or invalid range")
        previous = end
        stamps = set()
        for rel_frame in row["evidence_frames"]:
            check(rel_frame in frames, f"{cid}: frame outside manifest {rel_frame}")
            t = frames[rel_frame]
            check(t not in stamps and (start <= t < end or t == end == duration),
                  f"{cid}: duplicate or out-of-range frame {rel_frame}")
            stamps.add(t)
            evidence.add(rel_frame)
        captions = list(map(seconds, row["caption_times"]))
        check(len(row["caption_quotes"]) == len(captions) and captions == sorted(captions)
              and set(captions) <= stamps, f"{cid}: caption missing matching frame or out of order")
    if visual:
        check({c for c in cases if cases[c] == video} == {f"V005-{n:02}" for n in range(1, 6)},
              "invalid visual case set")
    else:
        check(previous == duration > 0, f"{rel}: incomplete timeline")
    return len(frames), manifest["total_contact_sheets"]



ARCHETYPES = ("broad_athletic", "slim_clean", "retro_stocky")
CODES = {"C1", "C2", "C3", "C4", "C5"}
DIMENSIONS = ["silhouette", "color", "layering", "texture", "context"]


def diagram(path, size=(900, 1200)):
    """Decode the release's non-interlaced RGB8 PNG stream without Pillow.

    For RGB8 every possible filtered byte is valid. After inflation, exact
    scanline lengths and valid filter opcodes guarantee reversible pixels.
    Restrict the published format to IHDR, consecutive IDATs and IEND.
    """
    blob = path.read_bytes()
    check(blob[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: PNG signature")
    pos = 8
    data = bytearray()
    while True:
        check(pos + 12 <= len(blob), f"{path}: truncated PNG")
        length, tag = struct.unpack_from(">I4s", blob, pos)
        end = pos + 8 + length
        check(end + 4 <= len(blob), f"{path}: truncated {tag}")
        crc = struct.unpack_from(">I", blob, end)[0]
        check(zlib.crc32(blob[pos+4:end]) == crc, f"{path}: CRC {tag}")
        chunk = blob[pos+8:end]
        if pos == 8:
            check(tag == b"IHDR" and chunk == struct.pack(">IIBBBBB", *size, 8, 2, 0, 0, 0),
                  f"{path}: expected RGB8 {size}")
        elif tag == b"IEND":
            check(not chunk and end+4 == len(blob) and data, f"{path}: invalid IEND")
            break
        else:
            check(tag == b"IDAT", f"{path}: unexpected chunk {tag}")
            data.extend(chunk)
        pos = end+4
    stride = size[0]*3+1
    expected = stride*size[1]
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(data, expected+1)
    except zlib.error as err:
        raise ValueError(f"{path}: invalid IDAT {err}") from err
    check(decoder.eof and not decoder.unused_data and len(raw) == expected and
          all(f <= 4 for f in raw[::stride]), f"{path}: incomplete/invalid scanlines")


def skill_material(skill, grammar):
    entry = (skill / "SKILL.md").read_text("utf8")
    check(len(entry.splitlines()) <= 70 and re.match(
        r"^---\nname: fashion-director\ndescription: [^\n]+\n---\n", entry)
        and "v2.0.0" in entry, "invalid v2 SKILL.md frontmatter, size or version")
    names = ["01-layer-reveal", "02-color-logic", "03-silhouette-geometry",
             "04-texture-contrast", "05-visual-critic"]
    materials = {"grammar/"+n: [] for n in names}
    materials.update({"archetypes/"+a.replace("_", "-"): ["A1", "A2", "A3"] for a in ARCHETYPES})
    materials.update({
        "critic/prompts/perceive": ["JSON", "layers", "reveal_points", "color_blocks", "A4"],
        "critic/prompts/critique": ["Top-2", "JSON", "fatal", "one_fix", *DIMENSIONS, *CODES],
        "critic/prompts/selfcheck": ["JSON", "身材羞辱", "单品", "one_fix"],
    })
    critic = grammar["visual_critic"]
    fields(critic, "", "steps dimensions banned_words", "visual_critic")
    check(len(critic["steps"]) == 6 and critic["dimensions"] == DIMENSIONS and
          set(critic["fatal_codes"]) == CODES and
          critic["weights"] == dict(zip(DIMENSIONS, [25,25,20,15,15])) and
          {"整体不错", "很有质感"} <= set(critic["banned_words"]), "invalid critic grammar")
    fields(critic["fatal_codes"], "C1 C2 C3 C4 C5", "", "hard failures")
    materials["grammar/"+names[-1]].extend([*CODES, *critic["banned_words"]])
    materials["critic/prompts/selfcheck"].extend(critic["banned_words"])
    for name, tokens in materials.items():
        rel = name + ".md"
        body = (skill / rel).read_text("utf8").strip()
        check(rel in entry and len(body) >= 120 and all(t in body for t in tokens),
              f"incomplete or unlinked skill material: {rel}")
    layer = grammar["layer_reveal"]
    points = layer["points"]
    check(set(points) == {"collar","cuff","hem","placket","v_placket","back_collar"} and
          points["collar"]["range_cm"] == [.5,1.5] and points["cuff"]["range_cm"] == [1,3]
          and points["hem"]["range_cm"] == [2,6] and points["hem"]["tucked_cm"] == 0
          and points["placket"]["range_cm"] == [10,15] and points["back_collar"]["condition"]
          and points["v_placket"]["landmark"] == "胸骨中段" and layer["paired_reveal_min"] == 2
          and layer["max_horizontal_lines"] == 3, "invalid reveal grammar")
    color = grammar["color_logic"]
    check(color["target_ratio"] == {"base": .6, "bridge": .3, "accent": .1}
          and color["min_delta_l"] == 15 and color["minor_temperature_min_points"] == 2
          and color["neutral_buffer_allowed"] is True, "invalid color grammar")
    shape, texture = grammar["silhouette_geometry"], grammar["texture_contrast"]
    check(set(shape["anchors"]) == {"A1","A2","A3","A4"} and
          set(shape["archetypes"]) == set(ARCHETYPES), "invalid geometry grammar")
    check(texture["axes"] == ["光泽","纹理","硬度","体感"] and
          texture["monochrome_min_levels"] == 3, "invalid texture grammar")


def anatomy(root, active, cases, rules):
    check(active.get("anatomy_dir") == "knowledge/anatomy/v2.0.0", "incorrect anatomy_dir")
    base = root / active["anatomy_dir"]
    grammar = read(base / "grammar.json")
    check(grammar["version"] == active["active_version"], "wrong grammar version")
    skill_material(root / ".agents/skills/fashion-director", grammar)
    cards, anti, images = {}, {}, set()
    for name, dest, prefix, polarity in (("cards", cards, "AN", "positive"),
                                         ("anti_patterns", anti, "AP", "counterexample")):
        path = base / (name + ".jsonl")
        for line_no, line in enumerate(path.read_text("utf-8-sig").splitlines(), 1):
            c = parse(line, f"{path}:{line_no}")
            fields(c, "card_id title source_case one_line_lesson image anti_pattern_id",
                   "archetypes rule_ids texture_axes counterfactual", path)
            cid = c["card_id"]
            check(re.fullmatch(prefix+r"-\d{2}", cid) and cid not in dest and
                  c["polarity"] == polarity and c["source_case"] in cases, f"{cid}: ID/source")
            dest[cid] = c
            check(c["license"] == "redrawn" and c["distribution"] == "public_safe"
                  and not c.get("real_image_private") and c["image"] == f"diagrams/{cid}_diagram.png",
                  f"{cid}: unsafe media")
            image = base / c["image"]
            diagram(image)
            images.add(digest(image))
            check(set(c["archetypes"]) <= set(ARCHETYPES) and
                  set(c["rule_ids"]) <= rules.keys() and len(set(c["rule_ids"])) == len(c["rule_ids"]),
                  f"{cid}: unknown archetype or bad rule_ids")
            fields(c["transfer"], " ".join(ARCHETYPES), "", cid)
            fields(c["geometry_anchors"], "A1_shoulder A2_waist A3_trouser A4_shoe_hem", "", cid)
            check(isinstance(c["layers"], list) and len(c["layers"]) >= 2, f"{cid}: layers")
            for layer in c["layers"]:
                fields(layer, "role desc fit", "", cid)
            check(isinstance(c["reveal_points"], list) and c["reveal_points"], f"{cid}: reveals")
            for point in c["reveal_points"]:
                fields(point, "point desc", "", cid)
                check(point["point"] in grammar["layer_reveal"]["points"] and
                      type(point["amount_cm"]) in (float,int) and 0 <= point["amount_cm"] < 100,
                      f"{cid}: reveal point")
            color = c["color_logic"]
            fields(color, "temperature face_contrast why_it_works", "", cid)
            total = 0
            for key in ("base", "bridge", "accent", "bottom_light"):
                group = color[key]
                check(isinstance(group,list) and (group or key=="bottom_light"), f"{cid}: {key}")
                for swatch in group:
                    fields(swatch, "name hex", "", cid)
                    ratio = swatch["ratio"]
                    check(re.fullmatch("#[0-9a-fA-F]{6}", swatch["hex"]) and
                          type(ratio) in (float,int) and 0 < ratio <= 1, f"{cid}: swatch")
                    total += ratio
            check(abs(total-1) < .00001, f"{cid}: color ratios")
    check(set(cards) == {f"AN-{i:02}" for i in range(1,17)} and len(anti) >= 8 and
          len(images) == len(cards)+len(anti), "missing cards or duplicate artwork")
    check({cases[c["source_case"]] for c in cards.values()} == set(CREATORS)
          and {a for c in cards.values() for a in c["archetypes"]} == set(ARCHETYPES),
          "incomplete corpus/archetype coverage")
    check({c["anti_pattern_id"] for c in cards.values()} == anti.keys() and
          {c["fatal_code"] for c in anti.values()} == CODES, "missing counterexample coverage")
    for key, c in anti.items():
        fields(c, "seen positive_card_id", "", key)
        check(cards[c["positive_card_id"]]["anti_pattern_id"] == key and
              any(c["fatal_code"] in rules[r]["fatal_codes"] for r in c["rule_ids"]),
              f"{key}: inconsistent counterexample")
    for rid, r in rules.items():
        fields(r, "", "anatomy_card_ids fatal_codes", rid)
        expected = sorted(k for k,c in cards.items() if rid in c["rule_ids"])
        check(sorted(r["anatomy_card_ids"]) == expected and set(r["fatal_codes"]) <= CODES,
              f"{rid}: bad anatomy/fatal links")
    diagram(base / "diagrams/preview_diagrams.png", (1260,1680))
    print(f"Atlas OK | {len(cards)} positive | {len(anti)} counterexamples | "
          f"{len(images)} RGB PNG + preview | 5 grammar / 3 prompts / 3 archetypes")


def validate(root, pointer, *, originals=False):
    active = read(pointer)
    version = active.get("active_version", active.get("version"))
    check(not active.get("rule_files"), "rule_files overrides validated domains")
    legacy = version == "1.0.0"
    domains = BASE_DOMAINS if legacy else BASE_DOMAINS | {"style-coherence"}
    if legacy:
        fields(active, "version rules_dir", "corpus", pointer)
        files = active["corpus"]
    else:
        fields(active, "active_version previous_version rules_dir", "corpus_files domains", pointer)
        files = active["corpus_files"]
        check(active.get("version", version) == version and active.get("corpus", files) == files,
              "inconsistent legacy pointer aliases")
        check(len(active["domains"]) == len(domains) and set(active["domains"]) == domains,
              "invalid domains")
        previous = active["previous_version"]
        check(re.fullmatch(r"\d+\.\d+\.\d+", previous) and previous != version and
              (version != "1.1.0" or previous == "1.0.0"), "invalid previous version")
        prior = read(root / "knowledge/releases" / f"v{previous}" / "active.json")
        check(prior.get("active_version", prior.get("version")) == previous and
              prior["rules_dir"] == f"knowledge/rules/v{previous}", "incorrect rollback pointer")
    check(re.fullmatch(r"\d+\.\d+\.\d+", version) and
          active["rules_dir"] == f"knowledge/rules/v{version}", "version/path mismatch")
    prior_version, count = HISTORY.get(version, (None, len(CREATORS)))
    if version in HISTORY:
        check(active.get("previous_version") == prior_version, "wrong previous version")
    required = {f"knowledge/corpus/{v}_looks.jsonl" for v in list(CREATORS)[:count]}
    check(len(files) == len(set(files)) and required <= set(files) and
          (version not in HISTORY or set(files) == required), "invalid corpus inventory")
    cases, evidence, rules = {}, set(), set()
    total_frames = total_sheets = 0
    for rel in files:
        n, sheets = corpus(root, rel, cases, evidence)
        total_frames += n
        total_sheets += sheets

    directory = root / active["rules_dir"]
    paths = sorted(directory.glob("*.yaml"))
    check({p.stem for p in paths} == domains, f"{directory}: wrong rule domains")
    rule_index = {}
    refs = multi = 0
    for path in paths:
        doc = read(path)  # YAML 1.2 restricted to JSON syntax
        check(doc.get("domain") == path.stem and doc.get("version") == version,
              f"{path}: wrong domain/version")
        check(isinstance(doc.get("rules"), list) and doc["rules"], f"{path}: no rules")
        for i, rule in enumerate(doc["rules"], 1):
            fields(rule, "id title status core_principle",
                   "applies_when decision_actions failure_modes exceptions supporting_cases",
                   f"{path} rule {i}")
            rid = rule["id"]
            check(rid not in rules and rule["status"] == "supported", f"{rid}: duplicate or inactive")
            rules.add(rid)
            rule_index[rid] = rule
            links = rule["supporting_cases"]
            check(len(set(links)) == len(links), f"{rid}: duplicate case")
            for cid in links:
                check(cid in cases, f"{rid}: unknown case {cid}")
            refs += len(links)
            if not legacy:
                fields(rule, "consensus_level", "source_videos", rid)
                sources = {cases[cid] for cid in links}
                check(sorted(rule["source_videos"]) == sorted(sources), f"{rid}: source_videos mismatch")
                level = "multi_source_consensus" if len(sources) > 1 else "single_source_supported"
                check(rule["consensus_level"] == level, f"{rid}: expected {level}")
                multi += len(sources) > 1
    if version in HISTORY:
        ledger = read(root / "knowledge/releases/v1.3.0/sha256.json")
        if version == "2.0.0":
            previous = root / "knowledge/releases/v1.3.0/active.json"
            check(digest(previous) == ledger["pointers"]["1.3.0"], "damaged v1.3.0 rollback")
            baseline = [root / "knowledge/rules/v1.3.0" / path.name for path in paths]
            for current, old in zip(paths, baseline):
                doc = read(current)
                doc["version"] = "1.3.0"
                for r in doc["rules"]:
                    r.pop("fatal_codes", None)
                    r.pop("anatomy_card_ids", None)
                check(doc == read(old), f"{current}: changed inherited rules")
            check(len(rule_index) == 31, "incomplete v2 rule inventory")
            anatomy(root, active, cases, rule_index)
        else:
            baseline = paths
            check(digest(pointer) == ledger["pointers"][version], f"pointer SHA256 v{version}")
        assets = baseline + [root / rel for rel in files]
        for rel in files:
            folder = "knowledge/sources/" + Path(rel).stem.split("_looks")[0] + "/"
            expected = {key for key in ledger["files"] if key.startswith(folder)}
            local = {path.relative_to(root).as_posix() for path in (root / folder).rglob("*")
                     if path.is_file() and path.suffix.lower() in {".jpg", ".mp4", ".md", ".json"}}
            check(local == expected, f"{folder}: source inventory mismatch")
            assets.extend(root / key for key in sorted(expected))
            if originals:
                source = root / folder
                original = source / read(source / "manifest.json")["video_path"]
                check(digest(original) == ledger["original_videos"][source.name],
                      f"{source.name}: original SHA256 mismatch")
        for path in assets:
            key = path.relative_to(root).as_posix()
            check(digest(path) == ledger["files"][key], f"SHA256 mismatch: {key}")
        verified = "v1.3.0 baseline + rollback pointer" if version == "2.0.0" else "pointer"
        print(f"SHA256 OK | {len(assets)} files + {verified}")
    print(f"OK v{version} | {len(cases)} cases | {len(evidence)} frames | "
          f"{len(paths)} YAML files | {len(rules)} rules | {refs} case links")
    print(f"{len(files)} {'video' if len(files) == 1 else 'videos'} | {total_frames} manifest images (incl. stills) | {total_sheets} contact sheets")
    if not legacy:
        print(f"{multi} multi_source_consensus | {len(rules) - multi} single_source_supported")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pointer", type=Path, default=ROOT / "knowledge/active.json")
    parser.add_argument("--originals", action="store_true",
                        help="also verify original MP4s (v001-004 require the local attachments)")
    try:
        args = parser.parse_args()
        validate(ROOT, args.pointer, originals=args.originals)
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"FAIL: {err}", file=sys.stderr)
        sys.exit(1)
