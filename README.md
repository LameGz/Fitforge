<div align="center">

# FITFORGE · v2.0.0

**视觉驱动男装审美系统 · 毒舌视觉验收专家 · Muse 纯图套件 · 推广手机端 PWA**

*告别“黑白灰百搭”空话 —— 用 5 套视觉解剖语法、24 张原创图版与 `C1–C5` 红点定位，10 秒看穿穿搭硬伤，一刀改出 Before → After。*

[![Version](https://img.shields.io/badge/version-v2.0.0-141312?style=flat-square)](#)
[![Skill](https://img.shields.io/badge/Skill-fashion--director%20v2.0.0-5C3D2E?style=flat-square)](#二交付包-2--视觉驱动审美-skill-v200--fastmcp)
[![Muse Pack](https://img.shields.io/badge/Muse%20Pack-Image--Only%20JSON-9B7748?style=flat-square)](#一交付包-1--muse-纯图片无视频-json-套件)
[![Frontend](https://img.shields.io/badge/Frontend-Vue%203%20%2B%20TS%20%2B%20PWA-4D6B4F?style=flat-square)](#三交付包-3--fitforge-对外推广手机端-pwa--桌面工作台--国模-api)
[![Privacy](https://img.shields.io/badge/Privacy-Default--Deny%20Guard-B3261E?style=flat-square)](#五隐私与版权防火墙)

</div>

---

## 三大核心交付包总览

Fitforge 由三套既可独立分发、又共享同一套视觉审美底座的交付包构成：

| # | 交付包 | 核心载体与位置 | 解决什么问题 |
| :-: | :--- | :--- | :--- |
| **1** | **Muse 纯图片 JSON 套件** | [public-demo/](exports/muse-pack/public-demo/) · [fitforge-muse-public.zip](exports/muse-pack/fitforge-muse-public.zip)（公开版）<br>`exports/muse-pack/private/`（本地私人实图版，`.gitignore` 隔离） | **零视频、纯静态图 + 结构化 JSON**，一键喂给 Muse 或任意多模态 Agent，让模型直接“看图学审美”。 |
| **2** | **视觉驱动审美 Skill v2.0.0 + FastMCP** | [.agents/skills/fashion-director/](.agents/skills/fashion-director/) · [knowledge/anatomy/v2.0.0/](knowledge/anatomy/v2.0.0/) · [app/mcp_server.py](app/mcp_server.py) | 打破纯文字 Skill 的模糊空谈：42 行精简入口 + 5 套视觉解剖语法 + 24 张 900×1200 原创图版 + 8 个 MCP 工具。 |
| **3** | **Fitforge 推广手机端 PWA + 精简桌面端 + 国模网关** | [frontend/](frontend/)（Vue 3 + TS + Pinia + PWA）· [app/](app/)（FastAPI + 视觉验收 + 9 大国模接口） | 面向外部访客的 **10 秒验收体验 / 30 秒风格卡 / 3:4 带二维码裂变海报**，以及面向主人的私人衣橱、日历打卡与脏衣篮闭环。 |

---

## 视觉图谱预览（100% 原创重绘，零肖像版权风险）

### 16 张正例男装视觉解剖图版（`AN-01` – `AN-16`）

> 每张图版均由 [draw_diagrams.py](knowledge/anatomy/v2.0.0/draw_diagrams.py) 使用 Pillow 原创绘制为 `900×1200` 杂志制版图，标注 `A1–A4` 四锚点、关键露边试穿参考值、材质四轴与衣片像素实测 `60/30/10` 色比条（另有 `AP-01` – `AP-08` 8 张常见翻车反例图版）。

![Fitforge 16 张原创男装视觉解剖图版](knowledge/anatomy/v2.0.0/diagrams/preview_diagrams.png)

### 16 件原创透明 PNG 男装单品插画（公开演示沙箱可用）

![Fitforge 16 件原创男装单品插画](data/wishlist_assets/preview.png)

---

## 一、交付包 1 — Muse 纯图片无视频 JSON 套件

专为 **Muse / 视觉多模态对话工具** 设计的纯图片离线知识包，彻底剔除原始视频、原始语音稿和外部视频链接，确保每张图都能被模型直接阅读与 SHA-256 校验：

- **公开演示版（已入库 GitHub）**：[exports/muse-pack/fitforge-muse-public.zip](exports/muse-pack/fitforge-muse-public.zip)（`15.42 MB`，40 张全原创 PNG：16 张单品插画 + 16 张正例图版 + 8 张反例图版）及解包目录 [exports/muse-pack/public-demo/](exports/muse-pack/public-demo/)。
- **本地私人全量版（严格 `.gitignore`，绝不上传）**：在本地运行 [scripts/build_muse_bundle.py](scripts/build_muse_bundle.py) 生成 `fitforge-muse-private.zip`（含个人现役衣橱抠图、待购清单、按感知哈希去重后的高质量案例静帧，以及可直接单文件上传的 `muse_inline_compact.json` 内嵌缩略图版）。

```bash
# 重新打包公开版与本地私人版（两次构建 ZIP 哈希 100% 一致）
python scripts/build_muse_bundle.py --mode both

# 运行 9 项自动化验收（0 视频、0 转录、全部图片解码 + SHA-256 校验）
python scripts/test_muse_bundle.py
```

使用方式见 [公开版 Muse 手册](exports/muse-pack/public-demo/README_FOR_MUSE.md)，支持直接复制开场 Prompt 喂给 Muse。

---

## 二、交付包 2 — 视觉驱动审美 Skill v2.0.0 + FastMCP

### 为什么 v2.0.0 彻底重写了 Skill？

旧版文字型 Skill 的通病是：只给规则编号和抽象形容词，模型看不到衣服边界、色块占比和反例，输出必然沦为“黑白灰很百搭”。Fitforge `v2.0.0` 将审美拆成 **5 套可落地到像素与比例的视觉语法**：

| 模块 | 文件 | 核心方法 |
| :--- | :--- | :--- |
| 精简执行入口 | [SKILL.md](.agents/skills/fashion-director/SKILL.md) | 42 行五步协议：先看图检索 Top-2 图版 → 拆五维证据 → 规则核分 → 毒舌验收 → 只改 1 件回镜前验证 |
| 叠穿露边语法 | [01-layer-reveal.md](.agents/skills/fashion-director/grammar/01-layer-reveal.md) | 领口 / V 口 / 下摆 / 袖口 / 腰头 / 裤脚 6 大露边点位与 `ΔL*` 明暗边界 |
| 色彩比例与反差 | [02-color-logic.md](.agents/skills/fashion-director/grammar/02-color-logic.md) | 60/30/10 面积配比、冷暖桥接色、靠脸第一寸肤发高/中/低对比策略 |
| 四锚点廓形几何 | [03-silhouette-geometry.md](.agents/skills/fashion-director/grammar/03-silhouette-geometry.md) | `A1` 肩峰落点 · `A2` 腰部转折 · `A3` 裤腿垂线 · `A4` 鞋头承托 |
| 材质四轴反差 | [04-texture-contrast.md](.agents/skills/fashion-director/grammar/04-texture-contrast.md) | 光泽 × 肌理 × 挺括 × 厚度四轴错层，拒绝全套纯棉或全套亮面 |
| 毒舌验收与红线 | [05-visual-critic.md](.agents/skills/fashion-director/grammar/05-visual-critic.md) | `C1` 轮廓失衡 / `C2` 腰线失踪 / `C3` 色彩断层 / `C4` 层次糊成一片 / `C5` 场景气象错位 + 空话与身材羞辱禁词表 |
| 三体型迁移路径 | [宽肩倒三角](.agents/skills/fashion-director/archetypes/broad-athletic.md) · [清爽偏瘦](.agents/skills/fashion-director/archetypes/slim-clean.md) · [复古厚实](.agents/skills/fashion-director/archetypes/retro-stocky.md) | 同一套公式按不同肩腰比给出差异化穿法，不再把窄肩少年感生套在宽肩健身骨架上 |
| 校验与多版本回滚 | [validate_knowledge.py](.agents/skills/fashion-director/scripts/validate_knowledge.py) | 零第三方依赖校验器，已验证 `v2.0.0` 及 `v1.3.0 / v1.2.0 / v1.1.0 / v1.0.0` 全线回滚指针 |

### FastMCP 服务（接入 Claude Desktop / Codex / Cursor / Muse）

[app/mcp_server.py](app/mcp_server.py) 提供 8 个标准 MCP 工具（`get_style_context`、`evaluate_outfit`、`visual_critique`、`recommend_outfits`、`log_wear`、`toggle_laundry`、`list_formulas`、`search_anatomy_cards`），同时支持 `stdio` 与 `streamable-http`：

```bash
cd app
uv run --with fastmcp --with fastapi --with pillow --with numpy python mcp_server.py
```

---

## 三、交付包 3 — Fitforge 对外推广手机端 PWA + 桌面工作台 + 国模 API

### 系统架构

```mermaid
flowchart LR
  subgraph Client["Vue 3 + TypeScript + Pinia + Vite PWA"]
    M["手机端 4-Tab\n今日 · 验收 · 衣橱 · 我的\n/m · /m/demo/:id · /m/r/:id"]
    D["精简桌面端三栏工作台\n定制/选衣 · 3:4 画布 · 规则/视觉验收/AI"]
  end

  subgraph Guard["Default-Deny 隐私守卫 (guard.py)"]
    PUB["公开演示沙箱\nFITFORGE_PUBLIC_DEMO=1\n3 体型 · 0 私人照片"]
    PRIV["私人模式\nFITFORGE_OWNER_PIN\nHttpOnly Cookie"]
  end

  subgraph Engine["视觉验收与闭环引擎 (app/)"]
    VC["视觉验收专家\n3:4 拼图 + Top-2 图版\nC1-C5 + 五维雷达"]
    FIX["单件替换寻优器\nBefore → After 实测涨分"]
    DAILY["日历打卡 · 脏衣篮\n3 次复穿晋升招牌公式"]
    GW["9 大国模统一网关\nDeepSeek · 通义千问 · 豆包\n智谱 GLM · Kimi · 硅基流动\n混元 · Ollama · Custom"]
  end

  M --> Guard
  D --> Guard
  PUB --> VC
  PRIV --> VC
  VC --> FIX
  PRIV --> DAILY
  PRIV --> GW
```

### 核心产品亮点

1. **对外推广手机端（10 秒出价值）**：
   - **三体型 10 秒体验**：宽肩倒三角 / 清爽偏瘦 / 复古厚实三套公开示范沙箱，零登录即可滑动切换并查看真实 Before → After 视觉验收报告。
   - **30 秒三步风格卡**：选轮廓 → 选五官对比 → 选风格气质，即刻生成含专属色板、黄金公式与避坑红线的可分享风格卡。
   - **毒舌视觉验收台**：3:4 拼图/试穿照叠加可点击 `C1–C5` 红点标注、倾斜 `-8°` 杂志级 `S/A/B/C` 评分印章、五维 SVG 对比雷达、对标解剖图版并排展示，以及「一键应用到画布」与 Top-3 单件替换。
   - **3:4 裂变海报（含真实二维码）**：浏览器 Canvas 直出 `1080×1440` 小红书/微信杂志验收海报，内嵌指向 `/m/r/:id` 只读分享页的可扫二维码，手机端优先调起系统原生分享。
2. **私人日常闭环与精简桌面端**：
   - 3:4 自由画布支持鼠标/触控单指拖拽、双指缩放与旋转、键盘微调与一键智能排版。
   - **打卡日历 + 脏衣篮 + 招牌公式**：今日实穿打卡自动累加穿着次数，到达洗护阈值自动标记待洗/在洗，同一核心搭配在 3 个独立日获高分好评后自动晋升「招牌公式」。
3. **国产大模型统一网关与开放接口**：
   - 内置 **DeepSeek、通义千问（Qwen-VL）、火山豆包（Doubao-Vision）、智谱 GLM-4V、Moonshot Kimi、硅基流动、腾讯混元、本地 Ollama 及自定义 OpenAI 兼容端点** 9 大预设，支持文本顾问、视觉识图/看图验收、试穿图三槽位独立配置。
   - 提供标准 `/api/v1/*` 开放接口与可选 Bearer Token 鉴权，自动输出 `curl / Python / Node.js` 调用示例及 `/docs` Swagger 文档。

---

## 四、快速启动

### 环境要求

- **Python 3.12+** 与 [`uv`](https://docs.astral.sh/uv/)（前端已预构建至 `frontend/dist/`，纯运行无需安装 Node/Bun）
- 如需二次开发前端：**Bun 1.3+** 或 Node 20+

### 模式 A：公开推广演示部署（推荐对外展示，物理隔离一切私人数据）

```bash
cd app
# Windows PowerShell:
$env:FITFORGE_PUBLIC_DEMO = "1"
uv run --with fastapi --with uvicorn --with pillow --with numpy --with python-multipart --with httpx --with fastmcp python server.py

# macOS / Linux:
# FITFORGE_PUBLIC_DEMO=1 uv run --with fastapi --with uvicorn --with pillow --with numpy --with python-multipart --with httpx --with fastmcp python server.py
```

访问推广手机端：`http://127.0.0.1:8765/m`（所有私人衣橱、个人照片与 API 密钥路由均返回 `401`）。

### 模式 B：本地私人衣橱模式（支持 PIN 锁与局域网手机直连）

```bash
cd app
# 可选：设置主人解锁 PIN（局域网访客默认只看到推广体验版，输入 PIN 解锁私人衣橱）
# $env:FITFORGE_OWNER_PIN = "2026"
uv run --with fastapi --with uvicorn --with pillow --with numpy --with python-multipart --with httpx --with fastmcp python server.py
```

启动后终端自动打印：
- 桌面端：`http://127.0.0.1:8765`
- 手机 PWA：`http://<你的局域网IP>:8765/m`（同 Wi-Fi 下手机浏览器打开可“添加到主屏幕”）
- OpenAPI 文档：`http://127.0.0.1:8765/docs`

### 前端开发与重新构建

```bash
cd frontend
bun install
bunx vue-tsc --noEmit
bun run build
```

---

## 五、隐私与版权防火墙

1. **Git 公开边界**：本仓库 `.gitignore` 严格拦截 `personal/`（个人照片与三维档案）、`data/wardrobe.json`、`data/items/`、`data/settings.local.json`（本地模型密钥）、`knowledge/sources/`（第三方视频与截帧）、`exports/muse-pack/private/` 及 `repos/`，仅包含原创代码、公开演示图版与合规文档。
2. **默认拒绝（Default-Deny）HTTP 边界**：[app/guard.py](app/guard.py) 在 `FITFORGE_PUBLIC_DEMO=1` 或未解锁 `FITFORGE_OWNER_PIN` 时拦截全部私人接口与 `/personal-media/*`，Service Worker（[frontend/public/sw.js](frontend/public/sw.js)）严禁缓存 `/personal-media/*` 与 `/api/*`。
3. **开源致谢与许可声明**：所有设计参考的上游开源仓库及其许可证（MIT / BSD-2-Clause / CC BY 4.0，严格排除 AGPL/GPL 源码搬运）均详列于 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

---

## 六、自动化验收记录

| 验收维度 | 命令 | 结果 |
| :--- | :--- | :--- |
| 知识库与五版本回滚 | `python .agents/skills/fashion-director/scripts/validate_knowledge.py` | **v2.0.0 + v1.0.0–v1.3.0 全部通过**（24 张原创图版 + 31 规则 + 58 案例） |
| Muse 纯图 JSON 套件 | `python scripts/test_muse_bundle.py` | **9/9 通过**（0 视频 / 0 转录 / 双次构建 SHA-256 一致） |
| 后端规则 + API + 视觉验收 + 安全 | `cd app && uv run ... python -m unittest test_rule_engine.py test_backend_api.py test_v2_critic_and_security.py` | **33/33 通过** · `ruff check .` 零告警 |
| 前端 TypeScript 与 PWA 构建 | `cd frontend && bunx vue-tsc --noEmit && bun run build` | **0 类型错误** · `vite build` 成功产物就绪 |

---

## 三方协作署名（Three-Way Co-Authored）

本项目架构审计、核心实现与本 `README.md` 由三方智能体协同完成：

- **Gemini Neon（主控架构 / Vue 3 前端与全链路集成）**：统筹三方圆桌与冻结接口契约 [docs/contracts/v2-api-and-schema.md](docs/contracts/v2-api-and-schema.md)，主导完成 Fitforge v2.0.0 推广手机端 PWA、视觉验收专家 UI、3:4 带二维码裂变海报、隐私网络守卫与全链路验收发布。
- **Claude Opus 5.5（视觉审美语法与对外产品总监）**：主导 Phase 1 毒舌造型审计与三项公网隐私/版权阻塞排查，奠定 5 套视觉解剖语法、`C1–C5` 验收框架、10 秒推广体验与 30 秒风格卡交互蓝图，并打造了初版极简杂志视觉设计体系与 v2 类型/接口底座。
- **Codex `gpt-6.3-astra`（Skill v2.0.0 / 原创图版 / Muse 套件 / 后端引擎）**：实现 42 行视觉驱动 Skill v2.0.0、24 张 Pillow 原创解剖图版、Muse 双套件确定性打包器与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)，以及后端 `guard / atlas / visual_critic / outfit_repair / demo / daily / mcp_server` 7 大模块与 33 项自动化测试。
