# Fashion Director 全量审计与 v1.3.0 发布记录

2026-12-26 · Windows / Python 3.12.10 · [活动指针](../knowledge/active.json) · [宽肩专题](../.agents/skills/fashion-director/references/broad-shoulder-archetype.md)

## 结论与范围

四个指针的校验均通过。v1.3.0 收录 58 例、31 条规则、187 条证据关联，58 例均被引用。原 30 条有 18 个编号在复核时的引擎中有直接报告分支。另 12 条依靠人工或间接逻辑，新增 T10 也只供 Skill 使用。校验通过仅表明下述结构和字节检查成立，不能证明每条穿衣建议都能自动执行。

仅改 Skill、知识库、待购数据与插画和本报告。并行期间 [引擎](../app/rule_engine.py) 由后端维护者更新。初读 SHA-256 为 `fd8c9da0562fdde25d6d3fa4be3f111f85e087184ad90032c1af0e715f15f481`，回放时为 `9e01ff0a93ff50def18c33f1a87bab120cbd15a283a33ad1ad6d0b20ddd9899b`，后者已增加 L05、新款穿法。以下按函数名定位，避免行号漂移。

## 八个原文件与新增专题

目录为 [fashion-director](../.agents/skills/fashion-director/SKILL.md)。复查全部 Markdown 相对链接均能解析。

| 文件 | 发现与处置 |
|---|---|
| SKILL.md | YAML 只有 name、description，目录与小写连字符名称相符。补充中文触发词、版本分流、项目根定位、档案优先与五种作用。 |
| references/item-first-decision-trees.md | 旧树把材质和层位混用的风险较高。新增羊毛外套、独立衬衫、薄针织、打底、吸睛配饰的判断表及退出条件。裤色上移改查 T10。 |
| references/unified-style-playbook.md | 保留少年感作为首片作者风格，明确其适用条件。旧统计限定四段教学，新增第五组实拍入口。 |
| references/personal-customization-framework.md | 保留按本人胸腰、肩背和大腿试穿，删除默认压低校园元素的建议。衬衫与薄针织争同一层时按任务择一。 |
| references/video-learning-protocol.md | 原示例占用 005，改用 006。补入无字幕实拍、补帧、照片与旧连续时间轴的不同约束，记录哈希基线。 |
| references/yibao-philosophy.md | 逐段核对首片编号，标明历史 T06 对应新 T10，保留个人经验语境。 |
| examples/brown-top-demo.md | 保留 v1.0.0 三形态原示范，明确历史编号和新版棕蓝白分支。 |
| scripts/validate_knowledge.py | 旧校验只看 JPEG 头尾，版本链及语料清单约束不完整。补入版本精确清单、SHA、补帧、图片、无字幕案例与独立原视频校验。 |
| 新增 references/broad-shoulder-archetype.md | 五例都给试穿和退出条件。国模段对照 server.py、llm_gateway.py 的预设查询、配置、测试、对话和返回字段。没有调用付费模型或发送个人档案。 |

## 四宿主发现与执行

| 宿主 | 项目发现 | 证据与限制 |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | 本机实测通过 | CLI 0.178.0，app-server 初始化后以本项目为 cwd 执行 skills/list 并 forceReload。返回 fashion-director、scope=repo、enabled=true，路径为当前入口。能发现不保证每次模型都会主动调用。 |
| [Muse Code](https://meta-models.github.io/muse-code-sdk/next/guides/extend/skills/) | 文档支持项目 .agents/skills | 目录、入口与两项元数据匹配。可用 muse skills list 和 muse skills validate 检查。本机 PATH 未发现 muse。 |
| [Antigravity](https://antigravity.google/docs/skills/) | App 与 CLI 文档支持工作区 .agents/skills | 需打开 style-commander 目录，技能位于第一层。本次未在该宿主启动对话。 |
| [Claude Code](https://code.claude.com/docs/en/skills) | 当前目录无法保证自动发现 | 文档列出项目 .claude/skills。可由宿主将 .claude/skills/fashion-director 链接到本技能目录，或直接读取入口。本任务无权创建该目录。本机 PATH 未发现 claude。 |

原 README 的三宿主零配置描述对 Claude Code 证据不足。脚本从真实路径向上定位项目，不能只复制单个 SKILL.md。四宿主执行仍需能访问完整项目与 Python 3.9+，仅 3.12.10 实测。校验器以 -ISB 运行隔离用户环境、禁用 site 和字节码，未加载第三方包。抽帧和插画制作另需 OpenCV、Pillow、NumPy，不影响校验。外部模型接入说明按后端契约核验，宿主发现与模型联网是不同测试。

## 逐条核对 v1.2.0 → v1.3.0

对照四个域的 applies_when、decision_actions、failure_modes、exceptions、supporting_cases 与引擎的 _evaluate、_notes、_resolve_roles 和 recommend_outfits。脚本用 AST 提取 report 的常量首参。表中“直接”仅说明有对应 ID，“间接”指其他代码提供部分效果，“人工”由 Skill 补全。引擎读取 JSON 子集 YAML 提供元数据，分数与触发条件来自 Python。

| 旧 ID | 规则作用 | 引擎实况与 v1.3.0 处理 |
|---|---|---|
| L01 | 有袖逐层包住 | 直接。层位重复和相邻 fit 逆序告警。增加正肩与羊毛外套分层，抱臂须实测。 |
| L02 | 马甲可见袖量 | 人工。无袖外层的露袖例外未单独计分。 |
| L03 | 留颈前开口 | 间接。_notes 有领型动作，无法检测顶下颌。补浅翻领和深立领。 |
| L04 | 腰位只标一次 | 直接。cropped 或收口触发，新增扎腰、银扣，无法检测真实露边长度。 |
| L05 | 敞襟分宽面 | 直接。复核版判断宽肩、非过宽短夹克、有裤、薄中层或内层且有指定领型或子类，雨风严寒排除。银扣还依赖名称含“银”。 |
| L06 | 中层承担任务 | 间接。分配槽位和热量限制不能判断衬衫门襟与针织过渡谁更需要，补二选一。 |
| L07 | 同色双立领错层 | 间接。T06 可判断近色，领高与下拉头需人工。 |
| T01 | 同色明度分级 | 直接。通用兜底可能在同明度档也报通过，仍需看边界。 |
| T02 | 暗底提亮或留肌理 | 直接。高对比档案本身也可能触发通过。加黑框米白内搭示范。 |
| T03 | 浅壳深中心 | 直接。全浅时任何深件都可满足代码，深鞋不等于有深内领。 |
| T04 | 强彩退让下装 | 直接。仅特定硬壳与白牛仔等组合开放个人例外。_sunny 在只有无雨开关时会近似判晴。 |
| T05 | 浅淡彩降低跳差 | 直接。看浅非中性色、深裤与 punch，未独立核实低饱和。修正指向 T10。 |
| T06 | 旧为裤色上移 | 直接但旧义错位。新 T06 改为相邻同色不同材质、纹理或明度。原十条关联与动作完整迁到 T10。 |
| T07 | 从图案内部取色 | 人工。主色计算无法替代纹样取色。 |
| T08 | 主点缀与重复 | 直接但旧义过宽。明确暗色基底和单件吸睛焦点。多处同色呼应只作为人工穿法。 |
| T09 | 蓝棕冷暖衔接 | 直接。代码以无中层、无 punch 且色差至少 32 等条件提示，未专判蓝棕。棕蓝白原例可人工引用。 |
| V01 | 裤口支撑上衣 | 直接。fit、腿型与臀腿档案取代真实裤口测量，试坐后再确认。 |
| V02 | 避免上下同软 | 直接。两件结构值都不超过 0.35 时提醒，未识别垂线例外。 |
| V03 | 表面质地反差 | 直接。结构差至少 0.25、纹理差或条纹配坑条，未比较实际光泽。 |
| V04 | 减少第二段外弧 | 人工。V07 对窄上衣的判断不可替代宽肩外撑分支。 |
| V05 | 裤长与鞋量 | 直接。正式度、结构和全黑延伸是近似，裤脚堆量仍靠试走。 |
| V06 | 线条与材质接风格 | 直接。绒面首尾或雨天机能裤鞋有分支，其余风格人工。 |
| V07 | 窄上装减裤侧外弧 | 直接。实际判断 slim 与超宽 wide_leg 或 barrel，不限定皮衣。 |
| S01 | 正式度协调 | 直接。上衣与鞋正式度差达到 0.45 报警，裤鞋另看 V05。 |
| S02 | 正肩皮衣配西裤 | 人工。S01 只作正式度参考。 |
| S03 | 做旧毛里配旧感靴 | 人工。无水洗与做旧靴专属判断。 |
| S04 | 刷蜡机车与窄长靴 | 人工。两片同作者，不能算跨作者验证。 |
| S05 | 鞋包带同组色 | 间接。包和腰带可筛选，没有三件联色判定。 |
| S06 | 帽兜与肩颈 | 人工。原作者窄肩经验须由本人主动选择。 |
| S07 | 上简下繁或局部焦点 | 间接。T08 只覆盖暗底子集，补坑条与细框镜示范。 |

**决定性的边界**。_same_tone 对有彩色取环距 ≤25°，缺色相回退色名。无彩色要求两者同为无彩且明度同档。_tonal_pairs 再看相邻主色的明度档、纹理或材料集合至少一项不同。T06 的 report 固定 personal，硬壳仅带 video_003，其余为空，不能把返回来源当作完整 YAML 引用。_accent 要求外套、裤均 low 且各为 neutral 饱和档或色相 200–235°。内层与配饰仅一件满足高饱和、格纹或非中性异调 muted 且 chroma≥15。鞋和包不计，白领或银扣不会单凭亮度触发。新 T10 没有自动分支。LOOK、BODY、FACE、PROFILE、W01、W02 属引擎状态或个人天气，不计作缺失 YAML。

**回滚边界**。在内存中逐个指定 ACTIVE_JSON 调用 load_active_knowledge，依次读到 20、30、30、31 条规则。v1.0.0 的 corpus 旧别名能被校验器理解，引擎的 corpus_files 列表仍为空。切换知识指针不会回退 Python 代码，旧版重放必须按当时语义解释 T06。历史规则目录均只读。

## 证据链

| 来源 | 案例 | 字幕引文 | 案例引用图 | 清单图 | 联系表 |
|---|---:|---:|---:|---:|---:|
| video_001 | 30 | 149 | 243 | 287 | 24 |
| video_002 | 16 | 82 | 147 | 191 | 16 |
| video_003 | 4 | 27 | 46 | 55 | 5 |
| video_004 | 3 | 22 | 35 | 38 | 4 |
| video_005 | 5 | 0 | 14 | 19 | 1 |
| 合计 | 58 | 280 | 485 | 590 | 50 |

前四片检查每行唯一 ID、作者、连续时间轴、引文与帧时刻配对、全清单路径、拼图索引和规则反向引用。保留四份原转写及其缺口，第二片开头缺转写，第三、四片同作者。没有重新人工转录 280 条旧引文。Pillow 完整解码 640 张 JPEG，所有视频帧尺寸匹配。原 MP4 重提后逐字节匹配 588/588 张视频帧。001、002、005 用顺序解码，003、004 需按原脚本逐次设置 CAP_PROP_POS_FRAMES，连续解码仅分别匹配 1/55、2/38，按原方式复现为 55/55、38/38。两张图文和新视频与附件逐字节哈希相同。

[第五组联系表](../knowledge/sources/video_005/contact_sheets/sheet_01.jpg) 对应 30 fps、400 帧、13.333 秒。逐格查看 0–13 秒共 14 张主采样，4、5 秒为其他穿法，11–13 秒为片尾。另查转场，补 #103 酒红坑条、#136 浅沙深领、#188 棕蓝白。V005-02 两张图文没有虚构时间，V005-03 在 8–10 秒看清腰部。五例按选定造型编目，不声称连续教学或镜头中出现的全部造型。纤维、针数、茶色镜、纯黑高领、裤脚等未能证实之处写入 evidence_limits。

[SHA-256 台账](../knowledge/releases/v1.3.0/sha256.json) 记录 670 个知识文件、四个指针和五个源视频。旧版原先没有可独立验证的历史摘要，本次建立的是本机基线。11 个旧 YAML 的前后哈希一致。按文件名排序拼接原始字节的目录摘要如下。

~~~
v1.0.0  2674172befdd3f261ea06ba3c671eb6dda5fc332935b70bbc33cfc8edb7b4a0e
v1.1.0  1c116ed7f0996f59acd47c39df161a5f1e936a90bc261bb8da85f7dfcd682eaf
v1.2.0  10c630859c1ef378a0674bb29d6ea7a548b77904d2835d80dc80ade37ef01ca5
~~~

## 回放与待购

- 12°C 无风雨，按两件新增商品的推荐 ID 调 evaluate_outfit。深棕夹克、藏青开衫、白 T 等为 92 分，L05 成立，T06 未误报。换底特律为 93 分，L05 和 T06 同时成立。条纹 Polo 为 93 分，L05、T06、T09 成立。两套指定组合换成雨天、风天、0°C 均不再报告 L05。分数为引擎估计。
- 黑派克、黑 T、黑运动裤与黑鞋无 T08，加钴蓝围巾触发，再加酒红中层取消。棕夹克、毛衣、亨利分别核对 L01、V02、L03，收腰藏摆、厚马甲露袖、浅雾蓝保留 L04、L02、T05 分支，属于规则检查，未真人试穿。
- 原始 14 件中 wish_ecru_jeans 已转入现役。读入时 24 现役、13 待购，新增后 24 现役、15 待购，39 个唯一 ID。未回写已购牛仔，避免同 ID 覆盖库存。两件均第一批，开衫 S+，Polo S。逐项验证推荐组合可解析，新增四个 PNG 均 600×750 RGBA，透明通道范围 0–255。[预览](../data/wishlist_assets/preview.png) 保留已购牛仔展示全部 16 套插画。

## 验证与复跑

候选指针预检通过后用同卷 replace 切换，复跑默认活动指针与三个只读回滚指针。五次内存篡改测试均拒绝，覆盖错误前序、JPEG 内容变化、图文越界、重复规则、重复案例。下面按项目根目录复跑。若旧视频附件不在原机器，移除 --originals 仍可核对项目内完整基线，不能据此声称已核对外部 MP4。

~~~powershell
$script = '.agents/skills/fashion-director/scripts/validate_knowledge.py'
python -ISB $script --originals
foreach ($version in '1.2.0','1.1.0','1.0.0') {
    python -ISB $script --originals --pointer "knowledge/releases/v$version/active.json"
    if ($LASTEXITCODE) { throw "Failed v$version" }
}
~~~

实测标准输出如下，四次退出码均为 0。输出中的 frames 统计案例引用的唯一图片，含两张图文。

~~~text
SHA256 OK | 659 files + pointer
OK v1.3.0 | 58 cases | 485 frames | 4 YAML files | 31 rules | 187 case links
5 videos | 590 manifest images (incl. stills) | 50 contact sheets
21 multi_source_consensus | 10 single_source_supported

SHA256 OK | 636 files + pointer
OK v1.2.0 | 53 cases | 471 frames | 4 YAML files | 30 rules | 170 case links
4 videos | 571 manifest images (incl. stills) | 49 contact sheets
20 multi_source_consensus | 10 single_source_supported

SHA256 OK | 636 files + pointer
OK v1.1.0 | 53 cases | 471 frames | 4 YAML files | 30 rules | 170 case links
4 videos | 571 manifest images (incl. stills) | 49 contact sheets
20 multi_source_consensus | 10 single_source_supported

SHA256 OK | 317 files + pointer
OK v1.0.0 | 30 cases | 243 frames | 3 YAML files | 20 rules | 86 case links
1 video | 287 manifest images (incl. stills) | 24 contact sheets
~~~
