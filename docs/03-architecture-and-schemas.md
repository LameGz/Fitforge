# 03 · “穿衣总指挥”系统编排与工程 Schema 蓝图

> 本文档给出明天即可直接落地的**目录编排、衣物建模 Schema、VLM 识别 Prompt、3:4 画布协议、MCP 工具接口、视频热更新管线与个人体貌三层画像**。

---

## 一、推荐目录编排（Muse / Codex / Claude 通用）

```text
F:\大模型项目\style-commander\
├── .agents/
│   └── skills/
│       └── fashion-director/           # 穿衣总指挥 Skill（Muse / Codex / Claude 原生自动发现）
│           ├── SKILL.md                # 轻量路由与编排指令（不塞海量衣橱与规则）
│           ├── references/             # 按需加载的方法论说明（来自 docs/02-styling-methodologies.md）
│           │   ├── color.md
│           │   ├── silhouette-proportion.md
│           │   ├── style-methods.md
│           │   └── video-learning.md
│           ├── workflows/              # 4 大核心工作流
│           │   ├── catalog-item.md     # 拍照识别与确认入库
│           │   ├── recommend-outfit.md # 场景/天气/画像 → 3 套真实搭配
│           │   ├── pre-purchase.md     # 买前兼容性与增益评估
│           │   └── learn-video.md      # 穿搭视频吸收 → 候选规则 → 回归发布
│           └── scripts/                # 校验/打分/画布生成脚本
├── knowledge/                          # 可持续热更新的审美知识资产（与 Skill 逻辑解耦）
│   ├── ontology/                       # Fashionpedia + 中文穿搭扩展词典
│   ├── rules/                          # 按域拆分的可执行 YAML 规则（color/proportion/silhouette/material）
│   ├── corpus/                         # look-corpus.jsonl（视频/图文提取的带证据穿搭样本）
│   ├── candidates/                     # 新视频抽出的待验证规则
│   ├── releases/                       # 版本快照（1.0.0 / 1.1.0 / ...）
│   └── active.json                     # 当前生效知识版本指针（支持热切换与回滚）
├── personal/                           # 私有数据（务必加入 .gitignore，绝不提交公开仓库）
│   ├── profile.yaml                    # 三层个人体貌、色彩与三词风格画像
│   ├── measurements.yaml               # 身体围度 + 3 件最满意成衣平铺基准尺寸
│   ├── photos/                         # 本人正/侧参考照（仅本地）
│   └── feedback/                       # 每日实穿与拒绝原因记录
├── data/                               # 个人衣橱数据库与图片资产（或挂载 Wardrowbe / Sardrobe）
│   ├── wardrobe.sqlite
│   ├── items/<item_id>/{original.jpg, cutout.webp, thumb.webp}
│   └── outfits/<outfit_id>.json
├── repos/                              # 已克隆的 19 个开源参考与底座仓库
└── docs/                               # 本套调研与设计手册
```

---

## 二、衣物结构化建模 Schema v1.0（明天直接用）

**建模铁律**：严格区分「**可观察事实（VLM）**」、「**可计算事实（前景 Mask + Lab 算法）**」、「**视觉推断（低置信度标 `needs_review`）**」和「**用户确认事实（锁定不被重跑覆盖）**」。

```json
{
  "schema_version": "1.0.0",
  "id": "item_0001",
  "name": "深灰色高腰阔腿西裤",
  "category": {
    "group": "bottom",
    "type": "trousers",
    "subtype": "wide_leg_dress_pants"
  },
  "construction": {
    "fit": "relaxed",
    "silhouette": "straight",
    "shoulder": null,
    "neckline": null,
    "collar": null,
    "sleeve_type": null,
    "sleeve_length": null,
    "garment_length": "full_length",
    "waist_rise": "high",
    "leg_shape": "wide_leg",
    "hem_shape": "straight",
    "hem_width_level": 4,
    "closure": "zipper"
  },
  "fabric": {
    "visual_material": ["suiting"],
    "fiber_composition": null,
    "texture": "fine",
    "sheen": "matte",
    "drape": 0.8,
    "structure": 0.4,
    "thickness": "medium",
    "stretch": null
  },
  "appearance": {
    "pattern": "solid",
    "palette": [
      { "name": "炭灰", "hex": "#414247", "lab": [28.1, 0.8, -3.1], "ratio": 0.94 },
      { "name": "中灰", "hex": "#717278", "lab": [48.1, 0.8, -3.4], "ratio": 0.06 }
    ],
    "color_source": "masked_image",
    "color_space": "CIELAB_D65",
    "visual_weight": 0.65
  },
  "styling": {
    "styles": ["minimal", "clean_fit", "commuter"],
    "occasions": ["office", "daily", "dinner"],
    "seasons": ["spring", "autumn"],
    "formality": 0.7,
    "layer_role": "bottom",
    "statement_level": 0.2
  },
  "personal_fit": {
    "size_label": null,
    "flat_measurements_cm": {},
    "fit_on_user": null,
    "comfort": null
  },
  "assets": {
    "original": "items/item_0001/original.jpg",
    "cutout": "items/item_0001/cutout.webp",
    "thumbnail": "items/item_0001/thumb.webp"
  },
  "inventory": {
    "status": "available",
    "wear_count": 0,
    "last_worn_at": null,
    "favorite": false
  },
  "provenance": {
    "model": "configured-vlm",
    "prompt_version": "1.0.0",
    "field_confidence": { "category.type": 0.98, "construction.leg_shape": 0.91, "fabric.visual_material": 0.65 },
    "user_locked_fields": [],
    "needs_review": ["fabric.visual_material"]
  }
}
```

### 必须统一的受控枚举表
| 字段 | 枚举值 |
|---|---|
| `category.group` | `top`、`outerwear`、`bottom`、`one_piece`、`shoes`、`bag`、`accessory` |
| `construction.fit` | `skinny`、`slim`、`regular`、`relaxed`、`oversized` |
| `construction.shoulder` | `fitted`、`dropped`、`raglan`、`structured` |
| `construction.leg_shape` | `skinny`、`straight`、`tapered`、`wide_leg`、`bootcut`、`flare`、`barrel` |
| `construction.waist_rise` | `low`、`mid`、`high` |
| `fabric.sheen` | `matte`、`semi_matte`、`satin`、`glossy` |
| `fabric.texture` | `smooth`、`fine`、`coarse`、`ribbed`、`fuzzy` |
| `inventory.status` | `available`、`laundry`、`repair`、`stored`、`retired` |

### VLM 拍照识别核心 Prompt 约束
1. 优先记录照片直接可观察的结构属性；品类、松量、几何廓形、衣长必须分别判断。
2. 下装必填腰位/裤腿形态/裤脚形态；上装必填领口/翻领/肩线/袖型/袖长。
3. 未拍洗标时不臆断精确纤维成分（`fiber_composition` 填 `null`）；平铺图不臆断真人穿着松量（`personal_fit.fit_on_user` 填 `null`）。
4. 仅输出中文颜色描述名，精确 HEX/Lab/占比由外部 Mask 像素算法回填。
5. 不确定字段一律标 `null` 并写入 `provenance.needs_review`；不编造品牌与价格。

---

## 三、3:4 搭配画布数据协议 & 推荐引擎分层

### 推荐引擎流水线（避免把上万种组合硬塞给大模型）
1. **硬约束过滤**：真实存在 + `status == available` + 未被用户禁止 + 符合温度与着装底线；
2. **规则粗排与多样性打分**（初始权重可调）：个人审美匹配 25% + 色彩协调 20% + 廓形比例 20% + 场景 15% + 天气舒适度 10% + 材质层次 5% + 新鲜感/复用率 5%；
3. **VLM / 总指挥复核**：每次固定输出 **3 套不同策略的方案**：
   - **A 稳妥方案**：最贴合既有习惯与高分实穿公式；
   - **B 提升方案**：用比例、材质或配色方法论拉高完成度；
   - **C 探索方案**：向三词法里的 Aspirational 风格或新吸收的博主风格迈出一步。
4. **画布数据协议**（推荐引擎只出 `item_id` 与理由，布局引擎按角色自动赋初始 3:4 归一化坐标，兼容 `repos/sardrobe`）：

```json
{
  "id": "outfit_001",
  "tier": "elevated",
  "rule_version": "1.0.0",
  "occasion": "office",
  "canvas": { "aspect_ratio": "3:4", "background": "#F3F1EC" },
  "items": [
    { "item_id": "item_0012", "role": "top", "x": 0.36, "y": 0.25, "scale": 0.95, "rotation": -3, "z": 3 },
    { "item_id": "item_0001", "role": "bottom", "x": 0.40, "y": 0.63, "scale": 1.10, "rotation": 0, "z": 2 },
    { "item_id": "item_0042", "role": "shoes", "x": 0.78, "y": 0.79, "scale": 0.62, "rotation": 12, "z": 4 }
  ],
  "color_breakdown": { "mode": "estimated_worn_area", "ratios": [{ "name": "炭灰", "hex": "#414247", "ratio": 0.58 }, { "name": "米白", "hex": "#F2EFE8", "ratio": 0.32 }, { "name": "黑", "hex": "#18181A", "ratio": 0.10 }] },
  "rule_matches": ["color.60_30_10", "proportion.high_waist", "volume.balance"],
  "explanation": ["浅色上装抬高视觉重心", "高腰垂感炭灰阔腿裤拉长下身", "黑鞋承接宽裤脚并稳住通勤正式度"],
  "alternatives": { "shoes": ["item_0048", "item_0061"] }
}
```

---

## 四、视频持续学习与规则热更新机制

```text
穿搭视频 → PySceneDetect 镜头切分 + Whisper 时间戳字幕
        → 多模态抽取 Look（同套多角度去重合并进 corpus/look-corpus.jsonl）
        → 跨视频聚类生成候选规则（knowledge/candidates/*.yaml，含正反例/成立条件/失效点）
        → 校验与冲突融合 + 个人衣橱回放回归测试
        → 写入 knowledge/releases/vX.Y.Z/ 并切换 knowledge/active.json（支持秒级回滚）
```

> **安全边界**：视频内容永远只能产出 `knowledge/candidates/` 里的结构化规则，**禁止直接改写 `SKILL.md` 核心指令**；每条历史推荐记录都绑定生成时的 `rule_version`，方便复盘对比。

---

## 五、个人体貌与审美三层画像模板（`personal/profile.yaml`）

首次建立控制在 **5～10 分钟**，不强求 3D 扫描：
1. **客观身体与成衣基准**：身高/肩宽/胸腰臀/裤内长（参考 ISO 8559-1）+ **量 3 件你穿得最满意的真实成衣平铺尺寸**（最爱 T 恤、裤子、外套——身体围度与成衣平铺尺寸分字段存）。
2. **视觉与风格坐标**：色彩冷暖/明度/彩度/对比度连续值 + 实测近脸友好/避雷色 + **Allison Bornstein 三词法**（现实/向往/情绪）+ 多维风格滑块（正式度/松量/极简度/彩度）+ 禁忌清单（如大 Logo、难打理面料）。
3. **真实穿着反馈闭环**：细化反馈标签（`今天穿了 / 喜欢颜色 / 喜欢廓形 / 比例不对 / 太正式 / 太普通 / 不舒服 / 衣服正在洗`），避免把“正在洗”误判成“不喜欢”。

---

## 六、标准 MCP / HTTP 工具契约（15 个核心接口）

让 API、MCP、CLI 和 JSON 文件导入共享同一套业务服务，Muse 与 Codex 均可无缝调用：

| 分组 | 工具名 | 职责 |
|---|---|---|
| 衣橱管理 | `wardrobe.list_items` / `get_item` / `search` | 浏览、查询详情、按属性/颜色/季节筛选 |
| 拍照入库 | `wardrobe.analyze_photo` / `confirm_item` / `update_item` | VLM 识图建模、用户确认入库、锁定手工修正字段 |
| 个人与规则 | `profile.get` / `rules.get_active` | 读取个人三层画像与当前生效规则版本 |
| 搭配与可视化 | `outfit.generate` / `score` / `render` / `replace_item` / `save` | 生成候选、规则评分、输出 3:4 画布卡、一键换单品、保存 |
| 闭环与学习 | `feedback.record` / `knowledge.propose_rule` | 记录穿着与拒绝原因、提交视频新抽出的候选审美规则 |
