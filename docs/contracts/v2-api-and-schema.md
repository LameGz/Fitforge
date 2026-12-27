# Fitforge v2.0.0 — Frozen Shared API & Schema Contract

> This file is the single source of truth for all Phase 2 builders (W1 Skill/Atlas, W2 Muse Pack & Diagrams, W3 Backend Critic/MCP/Demo/Daily, W4 Vue 3 Frontend Desktop & Public Promo Mobile PWA).

---

## 1. Visual Anatomy Card (`knowledge/anatomy/v2.0.0/cards.jsonl` & Muse Packs)

```json
{
  "card_id": "AN-01",
  "title": "深藏青短夹克 × 冰蓝翻领条纹 Polo × 高腰本白直筒",
  "source_case": "V005-02",
  "license": "redrawn | internal_only | owned",
  "distribution": "public_safe | private_only",
  "image": "images/AN-01_diagram.png",
  "real_image_private": "images/private/VA005_02_photo01.jpg",
  "polarity": "positive | counterexample | detail",
  "archetypes": ["broad_athletic", "slim_clean", "retro_stocky"],
  "rule_ids": ["L04", "L05", "T01", "T09", "V01"],
  "layers": [
    { "role": "outerwear", "desc": "深藏青白明线短宽正肩夹克", "closure": "open", "fit": "正肩·下摆落皮带上方" },
    { "role": "top", "desc": "冰蓝翻领棕蓝条纹细针 Polo", "closure": "v_open", "fit": "全扎腰·翻领外翻" },
    { "role": "bottom", "desc": "本白高腰直筒重磅长裤", "fit": "高腰直落" }
  ],
  "reveal_points": [
    { "point": "collar", "amount_cm": 3.5, "desc": "浅冰蓝翻领外翻覆盖深领 2/3，靠脸最亮" },
    { "point": "v_placket", "amount_cm": 12.0, "desc": "V口至胸骨中段，释放宽肩呼吸感" },
    { "point": "hem", "amount_cm": 0.0, "desc": "全扎腰露银扣黑皮带，绝不让横条纹越过腰线" }
  ],
  "color_logic": {
    "base": [{ "name": "深藏青", "hex": "#1C2638", "ratio": 0.44 }],
    "bridge": [{ "name": "冰蓝棕条纹", "hex": "#6E8EA8", "ratio": 0.16 }],
    "accent": [{ "name": "冰川蓝领", "hex": "#A8CBE0", "ratio": 0.06 }],
    "bottom_light": [{ "name": "本白", "hex": "#EFECE2", "ratio": 0.34 }],
    "temperature": "bridged",
    "face_contrast": "high",
    "why_it_works": "条纹同时含藏青与白/棕，把上深下浅缝合；夹克白明线与白裤遥相呼应"
  },
  "geometry_anchors": {
    "A1_shoulder": "正肩落肩峰±1cm，不靠落肩借宽",
    "A2_waist": "短夹克下摆 + 扎腰 + 银扣皮带三重锁定",
    "A3_trouser": "从臀部最宽处直落至鞋面，无膝下骤收",
    "A4_shoe_hem": "低帮德训或厚底德比稳接裤脚"
  },
  "texture_axes": ["硬挺明线棉布(哑/粗/挺)", "细针织(哑/细/柔)", "编织皮带(微光/编织)"],
  "counterfactual": ["若 Polo 不扎腰：横条纹越过腰线导致 C2 腰线失踪，腿线立短", "若内领收进外套：领口全暗、焦点掉到白裤"],
  "transfer": {
    "broad_athletic": "正肩短夹克敞开 + V口露锁骨 + 全扎腰露银扣，放大倒三角",
    "slim_clean": "外套可选微落肩 3cm 硬挺帆布增厚肩胸，下装选垂感直筒",
    "retro_stocky": "外层务必敞开拉两条纵线，内搭选细竖纹/纯色不勒腰"
  },
  "anti_pattern_id": "AP-01",
  "one_line_lesson": "最亮冷色贴脸，条纹缝合上深下浅，皮带给条纹画句号。"
}
```

---

## 2. Visual Critic Response (`POST /api/critic/review` & `POST /api/demo/critique`)

```json
{
  "version": "2.0.0",
  "critique_id": "crit_xxxxxxxx",
  "mode": "vlm | offline | demo_precomputed",
  "evidence_level": "flatlay | try_on | metadata_only",
  "asset_quality": "real_photos | mixed_assets | demo_illustrations",
  "archetype_id": "broad_athletic",
  "overall": 86,
  "grade": "A",
  "headline": "宽肩倒三角立住了，但胸前暗成一块，缺一圈 1.5cm 白领边。",
  "dims": {
    "silhouette": { "label": "轮廓几何", "score": 89, "note": "短宽敞开配直筒白牛，A1–A3 线条利落。" },
    "color": { "label": "色彩逻辑", "score": 82, "note": "深棕+纯黑对本白跳差偏硬，领口缺浅色回声。" },
    "layering": { "label": "层次露出", "score": 80, "note": "黑羊毛叠黑T糊成单层，浪费三层结构。" },
    "texture": { "label": "材质反差", "score": 91, "note": "磨砂皮 × 细羊毛 × 重磅牛仔，三层肌理分明。" },
    "context": { "label": "体态气象", "score": 88, "note": "10°C 晴天体感恰当，贴合宽肩高对比五官。" }
  },
  "fatal": [
    {
      "code": "C1 | C2 | C3 | C4 | C5",
      "severity": 2,
      "bbox": [0.35, 0.14, 0.30, 0.18],
      "region": "neckline",
      "seen": "中层黑羊毛与底层黑T在领口完全同暗（ΔL* < 6）",
      "why": "脸下第一寸缺少亮度缓冲，且与下半身本白牛仔割裂",
      "rule_ids": ["L05", "T01", "T09"]
    }
  ],
  "one_fix": {
    "action": "swap | tuck | open | roll | add | remove",
    "target_item_id": "item_u21_black_tee",
    "replacement_item_id": "item_u20_white_tee",
    "instruction": "把底层纯黑T换成纯白合身圆领T，仅在领口露 1.5cm 白边、下摆全扎腰。",
    "expected_delta": 8
  },
  "after": {
    "item_ids": ["..."],
    "items": [],
    "overall": 94,
    "grade": "S",
    "dims": {},
    "headline": "领口 1.5cm 白边接通白牛，Samba 三色闭环直接出门。"
  },
  "color_ratio": {
    "base": [{ "name": "深棕", "hex": "#3F2C22", "ratio": 0.34 }],
    "bridge": [{ "name": "炭黑", "hex": "#18181B", "ratio": 0.24 }],
    "accent": [{ "name": "本白", "hex": "#EFECE2", "ratio": 0.36 }],
    "temp": "bridged"
  },
  "anchors": { "A1": "pass", "A2": "pass", "A3": "pass", "A4": "pass" },
  "references": [
    {
      "card_id": "AN-01",
      "title": "深棕磨砂 × 深藏青薄拉链 × 白T三层",
      "image": "/anatomy-media/AN-01_diagram.png",
      "license": "redrawn",
      "matched_on": ["短宽正肩敞开", "三层薄叠穿", "高对比靠脸提亮"],
      "comparison_note": "参考图在领口保留 1.5cm 白色小三角做视觉第一落点，你当前黑叠黑丢失了这个提亮点。"
    }
  ],
  "collage_url": "/critic-media/crit_xxxxxxxx.jpg",
  "wear_actions": ["夹克全程敞开拉出两条竖线", "白T仅领口露1.5cm，下摆全扎腰"],
  "evidence": {
    "observed": ["可见单品平铺色块与轮廓比例", "3:4 合成拼图实测"],
    "inferred": ["真实肩腋抬臂余量与裤脚实测堆褶需镜前确认"]
  },
  "legacy_scores": { "wearability": 88, "cohesion": 86, "physique_edge": 85 }
}
```

---

## 3. All New v2.0.0 HTTP Endpoints

### Session & Owner Privacy Guard
- `GET /api/session` -> `{ mode: "private" | "public_demo", public_demo_only: bool, owner_pin_configured: bool, owner_unlocked: bool, app_name: "Fitforge", version: "2.0.0" }`
- `POST /api/owner/unlock` (`{ pin: string }`) -> sets `HttpOnly` session cookie `fitforge_owner`, returns `{ ok: true, owner_unlocked: true }`
- `POST /api/owner/lock` -> clears cookie

### Public Promo Demo Sandbox (ALWAYS accessible, ZERO private data, ZERO private photos!)
- `GET /api/demo/archetypes` -> returns 3 archetypes (`broad_athletic`, `slim_clean`, `retro_stocky`), each with profile summary, 3 style cards, curated demo wardrobe items (using original public-safe illustrations!), and precomputed featured looks!
- `GET /api/demo/archetypes/{archetype_id}` -> full archetype wardrobe + precomputed featured critique & Before/After fix!
- `POST /api/demo/onboarding` (`{ build: "inverted"|"h_slim"|"o_stocky", height_cm, weight_kg, contrast: "high"|"medium"|"low", styles: string[] }`) -> returns personalized shareable Style Card (`archetype_id`, `style_title`, `palette`, `formulas`, `dos`, `donts`, `reference_diagram_url`, `featured_critique`)!
- `POST /api/demo/critique` (`{ archetype_id, item_ids, weather? }`) -> returns full `CritiqueResult` with `mode: "demo_precomputed"` or `"offline"`, public-safe redrawn reference diagrams, and instant single-item swap `after`!
- `GET /api/critiques/{critique_id}` -> read-only shareable critique lookup for QR landing `/m/r/:id`!

### Visual Critic Closed-Loop (Private & VLM)
- `POST /api/critic/review` (`{ item_ids: string[], weather?: {...}, occasion?: string, use_vlm?: bool, locked_item_ids?: string[], tryon_photo_base64?: string }`) -> composes 3:4 collage, retrieves Top-2 Visual Anatomy cards, calls Chinese VLM (when configured & `use_vlm=true`) or offline visual geometry critic, computes best single-item `one_fix` + `after` re-evaluation, persists read-only critique record, returns full `CritiqueResult`!
- `POST /api/critic/fix` (`{ item_ids: string[], weather?: {...}, locked_item_ids?: string[], allow_wishlist?: bool }`) -> returns ranked Top-3 single-item repair options with `Before → After` score delta & visual rationale!
- `GET /api/anatomy/cards` (`?archetype=&distribution=`) -> lists Visual Anatomy Atlas cards (`public_safe` only in demo mode, full in private mode).

### Daily Check-In Calendar, Laundry Basket & Signature Formulas
- `POST /api/daily/checkin` (`{ date?: "YYYY-MM-DD", outfit_id?: string, title?: string, item_ids: string[], weather?: {...}, occasion?: string, rating: 1..5, would_repeat: bool, notes?: string }`) -> increments `wear_count` & `wears_since_wash`, marks items hitting wash threshold as `needs_wash=true`, appends check-in event, auto-computes & promotes Signature Formulas when a core signature hits ≥3 positive independent-day wears!
- `GET /api/daily/calendar` (`?month=YYYY-MM`) -> `{ events, streak_days, laundry_items, formulas }`
- `POST /api/daily/laundry/{item_id}` (`{ in_laundry: bool }`) -> sets `inventory.status = "laundry"` or `"available"`, resets `wears_since_wash=0` when marked washed (`in_laundry=false`).
- `GET /api/daily/formulas` -> returns promoted Signature Formulas + candidate progress (`2/3 wears`).

### Muse Portable Image-Only JSON Bundle
- `GET /api/muse/status` -> `{ public_ready: bool, private_ready: bool, public_manifest, private_manifest, download_urls }`
- `POST /api/muse/rebuild` -> triggers `build_muse_bundle.py` to refresh both bundles on demand.
- `GET /api/muse/download/{scope}` (`scope: "public" | "private"`) -> downloads `fitforge-muse-{scope}.zip` (private requires owner auth!).

### Static Media Mounts
- `/anatomy-media/*` -> `knowledge/anatomy/v2.0.0/diagrams/` (public-safe original redrawn editorial diagrams!)
- `/critic-media/*` -> `data/critic_renders/` (composed 3:4 collages)
- `/personal-media/*` -> STRICTLY protected by owner guard (401 in public demo mode or when PIN locked!).
