# 01 · GitHub 现成轮子全量评测与拆解手册

> 所有精选仓库均已浅克隆至 `F:\大模型项目\style-commander\repos\`（调研与验证日期：2026-12-25）。
> 注：Stars 与最近推送时间来自 2026-12-25 GitHub API 查询结果；未注明明确开源许可证的仓库**仅作架构与交互研究参考，禁止直接复制源码用于对外分发**。

---

## 一、个人衣橱底座与 Agent/MCP 接入轮子

| 本地目录 | GitHub 仓库 | Stars | License | 技术栈 | 核心价值与适用定位 | 坑点 / 注意事项 |
|---|---|---:|---|---|---|---|
| `repos/wardrowbe` | [Anyesh/wardrowbe](https://github.com/Anyesh/wardrowbe) | 973 | MIT | Next.js + FastAPI + PostgreSQL + Redis + Docker + rembg | **全栈自托管首选底座**。支持批量上传/抠图/分析/导出、Ollama & OpenAI 视觉打标、洗涤跟踪、穿着日历、统计分析、简体中文，且有 iOS/Android 客户端。**关键隐藏能力**：支持 `AI_INTERNAL_ENABLED=false` + `AI_UI_ENABLED=true`，把 AI 大脑完整让位给外部 Agent！ | 单张图默认不能拆多件衣服；跨视频时尚向量检索需外挂扩展表（按 UUID 关联） |
| `repos/mcp-wardrowbe` | [saya6k/mcp-wardrowbe](https://github.com/saya6k/mcp-wardrowbe) | 1 | MIT | Python MCP Server + Skill | 把 Wardrowbe API 封装成 **22 个 MCP 工具**（查衣橱、单品详情、搭配建议、记录穿着与洗涤）并附带 `skills/wardrowbe-skill/SKILL.md` | 不暴露图片上传和 PATCH 编辑接口，需按需补充；测试绑定 Wardrowbe 1.14.0 |
| `repos/tandpfun-wardrobe` | [tandpfun/wardrobe](https://github.com/tandpfun/wardrobe) | 2,361 | MIT | React + Vite PWA + Node `sharp` + Codex Skills | **Agent-First 轻量衣橱标杆（仅 ~30 文件）**。内建 `.agents/skills/import-clothes` 与 `generate-outfits` 两个高质量 Skill、`scripts/import-job-api.mjs` 严格 JSON Schema VLM 多单品检测、纯 Node 绿幕去色溢居中、`data/library.json` 本地库 | 默认字段偏简（缺版型松量/裤型/腰高/材质垂坠）；默认依赖 OpenAI Responses + gpt-image API |
| `repos/kashhq-closet` | [kashhq/closet](https://github.com/kashhq/closet) | 1 | MIT | Node + PostgreSQL 18 + PWA + Streamable HTTP MCP | **Agent 原生 MCP 协议教科书**。手机 PWA 拍照服务端自动抠图，README 直接把 **`Muse` / `Claude`** 当作接入示例，内置完整造型会话协议：`get_styling_context`、`get_closet_coverage`、`list_agent_requests`、`start_session`、`suggest_garment`、`suggest_outfit` | 依赖 Postgres 18 与 ~5GB 内存运行服务端抠图模型；项目较新（1★） |
| `repos/Libre-Closet` | [Lazztech/Libre-Closet](https://github.com/Lazztech/Libre-Closet) | 458 | AGPL-3.0 | TypeScript + MikroORM + SQLite/PG + Docker | 轻量单容器自托管 PWA，自带自动去背景、搭配日历与衣橱分享 | 颜色仅为单枚举，缺比例/版型/向量；**AGPL-3.0** 若未来对外开 SaaS 需谨慎 |
| `repos/closetlint` | [stephthegeek/closetlint](https://github.com/stephthegeek/closetlint) | 11 | GPL-3.0 | HTML + Python | **外部 AI 助手解耦协议参考**（必读 `docs/AI-ASSISTANT.md`）：通过标准 JSON/ZIP 导入导出让任何无 MCP 能力的 Agent 也能无缝协作 | GPL-3.0，建议借鉴其文件交换协议而非直接搬代码 |

---

## 二、衣物拍照识别与服装本体建模轮子

| 本地目录 | GitHub 仓库 | Stars | License | 技术栈 | 最值得直接抄/复用的部分 |
|---|---|---:|---|---|---|
| `repos/ai-wardrobe` | [AndyZhaoly/ai-wardrobe](https://github.com/AndyZhaoly/ai-wardrobe) | 0 | MIT | Python + Next.js | 拍照识别核心参考：必读 `backend/app/prompts/clothing_analysis.txt`（衣物分析 Prompt）、`backend/app/schemas/item.py`（Pydantic 模型）、`services/ai_service.py`、`prompts/recommendation.txt`、`prompts/item_pairing.txt` |
| `repos/fashionpedia-api` | [KMnP/fashionpedia-api](https://github.com/KMnP/fashionpedia-api) | 191 | BSD-2-Clause | JSON 本体 + Python API | **标准服装分类词典基座**。必读 `data/demo/category_attributes_descriptions.json`：**46 个服装类别与部件 + 294 个细粒度属性**（含 `tight/regular/loose (fit)`、`wide leg`、`bootcut`、`flare`、领型/袖型/长度等）。建议在其上叠加中文穿搭扩展词典（弯刀裤、老爹裤、落肩、正肩、短箱型、垂感西裤等） |
| `repos/Outfit-Inspiration-Assistant` | [XieYuxiang30/Outfit-Inspiration-Assistant](https://github.com/XieYuxiang30/Outfit-Inspiration-Assistant) | 1 | 未明确 | Python + Streamlit + Pydantic + ChromaDB | 仅参考其 `app/` 模块拆分（`wardrobe / recommend / rag / feedback / weather`）。**踩坑警告**：不要直接用它的 `detector.py`（未过滤服装类的通用 `yolov8n.pt` + 兜底对半切图会污染衣橱）、`extractor.py`（无 Key 写假数据）、`storage.py`（CLIP 只编码了文本而非图像） |

> 补充研究链接（未克隆，无明确 License 仅建议在线阅读思路）：[zolisia/fashion-tagger](https://github.com/zolisia/fashion-tagger)（Claude 视觉 API + JSON Schema 抽取 `neckline` / `silhouette` / 袖长 / 正式度）。

---

## 三、2D 搭配画布、可视化与规则解释轮子

| 本地目录 | GitHub 仓库 | Stars | License | 技术栈 | 最值得直接抄/复用的部分 |
|---|---|---:|---|---|---|
| `repos/sardrobe` | [omarkawach/sardrobe](https://github.com/omarkawach/sardrobe) | 4 | MIT | TypeScript + React + ONNX Runtime Web + WebMCP | **2D 可视化层首选原型底座（P0）**！已完整实现：浏览器端 DIS ISNet ONNX 抠图（WebGPU/WASM，隐私友好）、`OutfitCanvas.tsx`（3:4 画布、0~1 归一化坐标、0.25~4 缩放、图层顺序与旋转）、`OutfitCard.tsx`、`OutfitVariations.tsx`、`ComposePicker.tsx`、`outfit-layout.ts`、`wardrobe-schema.ts`。注：WebMCP 依赖浏览器支持，面向 Muse/Codex 仍需独立封装标准 MCP/HTTP API |
| `repos/mxrkiz-wardrobe` | [mxrkiz/wardrobe](https://github.com/mxrkiz/wardrobe) | 0 | AGPL-3.0 | Vanilla JS + Konva + IndexedDB + IMG.LY | **轻量“穿搭 Photoshop”交互参考**。值得研究：① 抠图失败后的**画布手动擦除修复** + 纯色 Flood Fill；② Konva 精确拖拽/缩放/旋转/参数输入；③ PNG 导出与全衣橱 JSON 离线备份。注意 AGPL-3.0 授权限制 |
| `repos/vestiq` | [kamil-kucharski/vestiq](https://github.com/kamil-kucharski/vestiq) | 12 | MIT | Kotlin + Jetpack Compose | **本地规则评分与搭配解释架构参考**。必读 `ClothingTaxonomy.kt`（分类本体）、`SmartStylist.kt`（本地搭配算法）、`StylistExplanation.kt`（推荐理由生成与算法解耦）。无需配置 Android 环境，直接读核心业务逻辑即可 |

### 通用前端/色彩开源依赖（通过 npm / pip 安装，无需克隆源码）
- **画布引擎**：第一版直接用 `sardrobe` 的 React 归一化画布；需要自由旋转/精细拼贴上 **[react-konva](https://github.com/konvajs/react-konva)**（6.4k★ · MIT）；重度海报编辑才上 **[fabric.js](https://github.com/fabricjs/fabric.js)**（31.6k★ · MIT）。
- **色彩计算与色条可视化**：前端用 **[Evercoder/culori](https://github.com/Evercoder/culori)**（1.3k★ · MIT，支持 OKLCH / Lab / Delta-E 色差）+ SVG 渲染 60-30-10 色条与明度对比图；后端测色用 **Mask 前景像素 + OpenCV 转 CIELAB + K-Means 聚类**（注意避开 `color-thief-py`，它源码默认丢弃 RGB>250 像素，白色衣服会测偏）。

---

## 四、已有穿搭 Agent Skills（总指挥插件层直接借鉴）

| 本地目录 | GitHub 仓库 | Stars | License | 语言 | 最值得抄的设计 |
|---|---|---:|---|---|---|
| `repos/jennie-style-decoder` | [zzoudongni/jennie-style-decoder](https://github.com/zzoudongni/jennie-style-decoder) | 1 | MIT代码 | 中/英 | **第 1+3 层最核心骨架**：`look-corpus.jsonl`（原始观察语料）→ `style-evidence-clusters.json`（带正反例的证据聚类）→ `adaptation-rules.md` + `profile-form.html`（交互式个人问卷与 Keep/Adjust/Avoid 转译）→ Python 校验脚本 + 多平台 `adapters/` |
| `repos/outfit-formulas` | [andy-xie-week/outfit-formulas](https://github.com/andy-xie-week/outfit-formulas) | 0 | MIT主体 | 中文 | **穿搭公式与硬规则规范**：12 套经典公式均含「文化原型、固定构成、成立条件、失效点、气候适配」；`references/fit-rules.md` 总结了 4 条极简硬规则与出门前 5 条自检 |
| `repos/clothy` | [zironglv/clothy](https://github.com/zironglv/clothy) | 7 | MIT | 中文 | **中文 Skill + 持久化衣橱编排**：清晰分离 `SKILL.md`、命令路由、衣物识别、个人画像、推荐模块与数据库 |
| `repos/fashion-skill` | [googlarz/fashion-skill](https://github.com/googlarz/fashion-skill) | 31 | CC BY 4.0 | 英文 | **日常交互工作流宝库**：快录/精录双模式（`wardrobe-sprint.md`）、HTML 平铺搭配卡（`outfit-builder.md`）、暗色衣橱网格可视化（`visualize.md`）、3 次高满意度自动沉淀个人公式（`formulas.md`）、买前检查协议 |
| `repos/outfit-lookbook` | [uniquezq/outfit-lookbook](https://github.com/uniquezq/outfit-lookbook) | 0 | MIT | 中/英 | 基于衣橱真实照片组织成套搭配与 Lookbook 的 Skill 设计 |
| `repos/outfit-stylist-skill` | [kingqiu/outfit-stylist-skill](https://github.com/kingqiu/outfit-stylist-skill) | 2 | NOASSERTION | 中文 | 中文搭配顾问人设、用户画像与竖版搭配板输出规范（仅参考设计） |
| `repos/wardrobe-stylist` | [freyasusu/wardrobe-stylist](https://github.com/freyasusu/wardrobe-stylist) | 0 | 未明确 | 中/英 | 「收集穿搭灵感」与「出门推荐」双工作模式共存的 Skill 组织思路（仅参考设计） |

---

## 五、本阶段暂不克隆的重型/依赖型工具（按需 pip/API 调用）

| 能力 | 推荐组件 | 暂不克隆原因 & 接入方式 |
|---|---|---|
| 单件衣服后端抠图 | [danielgatis/rembg](https://github.com/danielgatis/rembg)（26.4k★ · MIT）+ [BiRefNet](https://github.com/ZhengPeng7/BiRefNet)（4.6k★） | 直接 `pip install rembg`，优先测试内置 `birefnet-general` / `birefnet-general-lite` |
| 视频镜头切分 & 转写 | [PySceneDetect](https://github.com/Breakthrough/PySceneDetect)（5.9k★）+ [Whisper](https://github.com/openai/whisper)（115.5k★） | 做第 1 层视频学习流水线时直接 pip 安装调用 |
| 视频/服装多模态理解 | [Qwen3-VL](https://github.com/QwenLM/Qwen3-VL)（20.4k★）或云端 VLM API | MVP 阶段直接调用 VLM API + 严格 JSON Schema，成本远低于自建多卡推理 |
| 时尚跨模态视觉检索 | [Marqo-FashionSigLIP](https://huggingface.co/Marqo/marqo-fashionSigLIP) + [pgvector](https://github.com/pgvector/pgvector) | 第二阶段接入，用来实现“用视频里的外套找我衣橱里最像的一件” |
| 真人全身拆多件 / Try-Off | [SegFormer B2 Clothes](https://huggingface.co/mattmdjaga/segformer_b2_clothes) + [SAM 2](https://github.com/facebookresearch/sam2) / [TEMU-VTOFF](https://github.com/davidelobba/TEMU-VTOFF)（CC BY-NC） | MVP 阶段靠单件平铺/挂拍避开多人复杂分割，后续按需加装 |
| DeepFashion2 数据集 | [DeepFashion2](https://github.com/switchablenorms/DeepFashion2) | 49 万图重型训练数据集，个人 MVP 无需自训检测模型 |
