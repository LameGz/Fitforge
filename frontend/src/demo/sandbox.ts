/* ──────────────────────────────────────────────────────────────
 * Public-safe promo demo sandbox (zero private photos, zero celeb IP).
 * Used as fallback when backend is offline or to enrich demo cards.
 * ────────────────────────────────────────────────────────────── */
import type { Item, Placement } from '@/types'
import type {
  ArchetypeId,
  CritiqueResult,
  DemoArchetype,
  OnboardingInput,
  StyleCard,
} from '@/types/v2'
import { garmentSvg, type GarmentKind, type GarmentStyle } from './garments'

function makeItem(
  id: string,
  name: string,
  group: Item['category']['group'],
  type: string,
  role: string,
  kind: GarmentKind,
  style: GarmentStyle,
  colorName: string,
): Item {
  const svg = garmentSvg(kind, style, id.replace(/[^a-z0-9]/gi, ''))
  return {
    id,
    name,
    category: { group, type, subtype: kind },
    appearance: {
      semantic_color: colorName,
      palette: [{ name: colorName, hex: style.color, ratio: 0.8 }],
    },
    styling: { layer_role: role, allowed_roles: [role] },
    assets: { cutout: svg, thumbnail: svg },
  }
}

const DEMO_ITEMS_BROAD: Item[] = [
  makeItem('demo_b_suede', '深棕正肩短宽夹克', 'outerwear', 'jacket', 'outerwear', 'jacket', { color: '#3F2C22', accent: '#EFECE2', stitch: '#6E5240' }, '深棕'),
  makeItem('demo_b_navy_jkt', '深藏青白明线工装夹克', 'outerwear', 'jacket', 'outerwear', 'jacket', { color: '#1C2638', accent: '#A8CBE0', stitch: '#EAE6DC' }, '深藏青'),
  makeItem('demo_b_blk_knit', '纯黑精纺圆领薄毛衣', 'top', 'knit', 'mid_layer', 'knit', { color: '#1B1C20' }, '炭黑'),
  makeItem('demo_b_stripe_polo', '冰蓝领棕蓝条纹针织 Polo', 'top', 'polo', 'mid_layer', 'polo', { color: '#2F3D52', accent: '#A8CBE0', pattern: 'stripe' }, '冰蓝条纹'),
  makeItem('demo_b_wht_tee', '纯白合身圆领重磅打底 T', 'top', 'tee', 'top', 'tee', { color: '#F5F3EE' }, '纯白'),
  makeItem('demo_b_blk_tee', '纯黑合身圆领打底 T', 'top', 'tee', 'top', 'tee', { color: '#171719' }, '纯黑'),
  makeItem('demo_b_ecru_jeans', '14oz 本白高腰直筒牛仔', 'bottom', 'jeans', 'bottom', 'trousers', { color: '#EFECE2' }, '本白'),
  makeItem('demo_b_charcoal_tr', '炭灰垂感微阔西裤', 'bottom', 'trousers', 'bottom', 'wide', { color: '#35373C' }, '炭灰'),
  makeItem('demo_b_samba', '黑白拼色低帮德训鞋', 'shoes', 'sneaker', 'shoes', 'sneaker', { color: '#18181B', accent: '#F4F1EA', sole: '#B8844A' }, '黑白生胶'),
  makeItem('demo_b_boot', '深棕翻毛皮切尔西靴', 'shoes', 'boot', 'shoes', 'boot', { color: '#4A3428', sole: '#241B15' }, '深棕'),
]

const DEMO_ITEMS_SLIM: Item[] = [
  makeItem('demo_s_canvas', '雾霾蓝微落肩硬挺帆布夹克', 'outerwear', 'jacket', 'outerwear', 'jacket', { color: '#61778E', accent: '#F4F1EA' }, '雾霾蓝'),
  makeItem('demo_s_cardigan', '燕麦灰粗针 V 领开衫', 'top', 'cardigan', 'mid_layer', 'cardigan', { color: '#B7B0A4', accent: '#5C4B3B' }, '燕麦灰'),
  makeItem('demo_s_ox_shirt', '微宽松天蓝牛津纺衬衫', 'top', 'shirt', 'mid_layer', 'shirt', { color: '#B9CFE3', accent: '#DCE9F4' }, '天蓝'),
  makeItem('demo_s_wht_tee', '纯白 280g 重磅圆领 T', 'top', 'tee', 'top', 'tee', { color: '#F7F5F0' }, '纯白'),
  makeItem('demo_s_khaki', '卡其双褶廓形直筒裤', 'bottom', 'chino', 'bottom', 'wide', { color: '#C2B194' }, '卡其'),
  makeItem('demo_s_indigo', '原色深蓝直筒牛仔', 'bottom', 'jeans', 'bottom', 'trousers', { color: '#243146' }, '深靛蓝'),
  makeItem('demo_s_derby', '深棕厚底圆头德比鞋', 'shoes', 'derby', 'shoes', 'derby', { color: '#4B3629' }, '深棕'),
  makeItem('demo_s_sneaker', '米白复古跑鞋', 'shoes', 'sneaker', 'shoes', 'sneaker', { color: '#EAE5DA', accent: '#9B8E7E', sole: '#D8CFC0' }, '米白'),
]

const DEMO_ITEMS_STOCKY: Item[] = [
  makeItem('demo_r_coat', '炭黑直身硬挺工装大衣', 'outerwear', 'jacket', 'outerwear', 'jacket', { color: '#24262B', accent: '#D8D2C5' }, '炭黑'),
  makeItem('demo_r_olive', '深橄榄绿底特律短夹克', 'outerwear', 'jacket', 'outerwear', 'jacket', { color: '#3F4A3C', accent: '#C8B99D' }, '深橄榄'),
  makeItem('demo_r_check', '低饱和蓝棕细格纹衬衫', 'top', 'shirt', 'mid_layer', 'shirt', { color: '#4A5B6B', accent: '#8E6D4F', pattern: 'check' }, '蓝棕格纹'),
  makeItem('demo_r_vknit', '深海军蓝 V 领细针毛衣', 'top', 'knit', 'mid_layer', 'knit', { color: '#202B3D' }, '深海蓝'),
  makeItem('demo_r_offwhite', '暖米白合身打底 T', 'top', 'tee', 'top', 'tee', { color: '#EFEAE0' }, '暖米白'),
  makeItem('demo_r_cord', '深咖宽直筒灯芯绒长裤', 'bottom', 'trousers', 'bottom', 'trousers', { color: '#4A3A30', pattern: 'cord' }, '深咖'),
  makeItem('demo_r_navy_tr', '深藏青高腰垂感直筒裤', 'bottom', 'trousers', 'bottom', 'trousers', { color: '#1F293A' }, '深藏青'),
  makeItem('demo_r_boot', '黑皮厚底工装短靴', 'shoes', 'boot', 'shoes', 'boot', { color: '#1B1B1D', sole: '#2F2F33' }, '纯黑'),
]

export const DEFAULT_DEMO_PLACEMENTS: Record<string, Placement> = {
  outerwear: { item_id: '', role: 'outerwear', x: 0.36, y: 0.32, scale: 1.04, rotation: -3, z: 30 },
  mid_layer: { item_id: '', role: 'mid_layer', x: 0.64, y: 0.30, scale: 0.92, rotation: 3, z: 20 },
  top: { item_id: '', role: 'top', x: 0.72, y: 0.24, scale: 0.72, rotation: 6, z: 15 },
  bottom: { item_id: '', role: 'bottom', x: 0.50, y: 0.68, scale: 1.06, rotation: 0, z: 25 },
  shoes: { item_id: '', role: 'shoes', x: 0.78, y: 0.84, scale: 0.76, rotation: -6, z: 40 },
}

export function autoDemoPlacements(items: Item[]): Placement[] {
  const seen: Record<string, number> = {}
  return items.map((it) => {
    const role = String(it.styling?.layer_role || it.category.group || 'top')
    const base = DEFAULT_DEMO_PLACEMENTS[role] ?? DEFAULT_DEMO_PLACEMENTS.top
    const idx = seen[role] ?? 0
    seen[role] = idx + 1
    return {
      ...base,
      item_id: it.id,
      role,
      x: Math.min(0.88, Math.max(0.14, base.x + idx * 0.08)),
      y: Math.min(0.88, Math.max(0.14, base.y + idx * 0.04)),
      z: base.z + idx * 2,
    }
  })
}

const CRITIQUE_BROAD: CritiqueResult = {
  version: '2.0.0',
  critique_id: 'demo_broad_01',
  mode: 'demo_precomputed',
  evidence_level: 'flatlay',
  asset_quality: 'demo_illustrations',
  archetype_id: 'broad_athletic',
  overall: 85,
  grade: 'A',
  headline: '宽肩倒三角立住了，但胸口黑叠黑糊成一块，缺一圈 1.5cm 白领边。',
  dims: {
    silhouette: { label: '轮廓几何', score: 90, note: '正肩短宽敞开配高腰直筒白牛，倒三角优势完整保留。' },
    color: { label: '色彩逻辑', score: 81, note: '深棕+纯黑对本白牛仔跳差偏硬，脸下第一寸缺浅色过渡。' },
    layering: { label: '层次露出', score: 78, note: '黑薄毛衣叠黑 T 领口 ΔL* < 6，浪费了三层叠穿结构。' },
    texture: { label: '材质反差', score: 91, note: '磨砂皮 × 细羊毛 × 14oz 牛仔，肌理对比克制高级。' },
    context: { label: '体态气象', score: 86, note: '12°C 晴天恰好，压住宽肩体量同时贴合高对比冷白肤色。' },
  },
  fatal: [
    {
      code: 'C4',
      severity: 2,
      bbox: [0.38, 0.17, 0.26, 0.16],
      region: 'neckline',
      seen: '中层纯黑薄毛衣与底层纯黑 T 在领口完全同暗，看不出内层边界',
      why: '脸下缺少提亮锚点，整套视觉重心直接掉到白色裤腿上',
      rule_ids: ['L05', 'T01', 'T09'],
    },
  ],
  one_fix: {
    action: 'swap',
    target_item_id: 'demo_b_blk_tee',
    replacement_item_id: 'demo_b_wht_tee',
    instruction: '把底层纯黑 T 换成纯白合身圆领 T，领口仅露 1.5cm 白边、下摆全扎腰。',
    expected_delta: 9,
  },
  after: {
    item_ids: ['demo_b_suede', 'demo_b_blk_knit', 'demo_b_wht_tee', 'demo_b_ecru_jeans', 'demo_b_samba'],
    items: [],
    overall: 94,
    grade: 'S',
    dims: {
      silhouette: { label: '轮廓几何', score: 91, note: '短宽敞开 + 扎腰白牛，倒三角线条利落。' },
      color: { label: '色彩逻辑', score: 95, note: '领口 1.5cm 白边接通本白牛仔，黑白棕三色闭环。' },
      layering: { label: '层次露出', score: 94, note: '三层清晰分工，领口形成第一视觉落点。' },
      texture: { label: '材质反差', score: 93, note: '粗糙皮面 × 细针织 × 重磅牛仔。' },
      context: { label: '体态气象', score: 92, note: '高对比白边贴脸直接提气色。' },
    },
    headline: '领口 1.5cm 白边直接打通白牛与德训，三色闭环 S 级出门。',
  },
  color_ratio: {
    base: [{ name: '深棕', hex: '#3F2C22', ratio: 0.34 }],
    bridge: [{ name: '炭黑', hex: '#1B1C20', ratio: 0.26 }],
    accent: [{ name: '本白', hex: '#EFECE2', ratio: 0.4 }],
    temp: 'bridged',
  },
  anchors: { A1: 'pass', A2: 'pass', A3: 'pass', A4: 'pass' },
  references: [
    {
      card_id: 'AN-01',
      title: '深藏青短夹克 × 冰蓝条纹 Polo × 本白直筒',
      image: '/anatomy-media/AN-01_diagram.png',
      license: 'redrawn',
      matched_on: ['正肩短宽敞开', '靠脸浅色提亮', '本白高腰直筒'],
      comparison_note: '参考图把最亮色放在领口贴脸；你当前黑叠黑丢失了这个提亮点，换白 T 露 1.5cm 领边立解。',
    },
  ],
  wear_actions: ['深棕短夹克全程敞开，用垂直门襟切出两条纵线', '白 T 仅露 1.5cm 领边，下摆必须全扎腰保住高腰线'],
  evidence: {
    observed: ['3:4 示范平铺与单品色块比例', '宽肩倒三角 4 锚点几何校验'],
    inferred: ['真实肩峰贴合与袖长余量需实穿镜前确认'],
  },
  item_ids: ['demo_b_suede', 'demo_b_blk_knit', 'demo_b_blk_tee', 'demo_b_ecru_jeans', 'demo_b_samba'],
}

const CRITIQUE_SLIM: CritiqueResult = {
  version: '2.0.0',
  critique_id: 'demo_slim_01',
  mode: 'demo_precomputed',
  evidence_level: 'flatlay',
  asset_quality: 'demo_illustrations',
  archetype_id: 'slim_clean',
  overall: 83,
  grade: 'A',
  headline: '清爽明度阶梯很稳，但薄开衫塌肩，换硬挺帆布立涨胸肩体量。',
  dims: {
    silhouette: { label: '轮廓几何', score: 79, note: '偏瘦骨架穿柔软开衫缺少肩胸支撑，容易显单薄。' },
    color: { label: '色彩逻辑', score: 88, note: '雾蓝 × 天蓝 × 本白明度阶梯清爽干净。' },
    layering: { label: '层次露出', score: 84, note: '领口与下摆双露边，立体感充足。' },
    texture: { label: '材质反差', score: 81, note: '针织与棉质偏软，缺一层硬挺筋骨。' },
    context: { label: '体态气象', score: 85, note: '16°C 春秋通穿，少年感与松弛感兼得。' },
  },
  fatal: [
    {
      code: 'C1',
      severity: 2,
      bbox: [0.22, 0.16, 0.56, 0.22],
      region: 'shoulders',
      seen: '外层柔软针织贴合偏窄肩线，上半身视觉宽度不足',
      why: '172/60 骨架需要 2–3cm 微落肩硬挺面料托起肩胸轮廓',
      rule_ids: ['L01', 'L04', 'V01'],
    },
  ],
  one_fix: {
    action: 'swap',
    target_item_id: 'demo_s_cardigan',
    replacement_item_id: 'demo_s_canvas',
    instruction: '把外层柔软开衫换成雾霾蓝微落肩硬挺帆布夹克，袖口自然挽一道。',
    expected_delta: 9,
  },
  after: {
    item_ids: ['demo_s_canvas', 'demo_s_ox_shirt', 'demo_s_wht_tee', 'demo_s_khaki', 'demo_s_derby'],
    items: [],
    overall: 92,
    grade: 'S',
    dims: {
      silhouette: { label: '轮廓几何', score: 93, note: '硬挺帆布撑起上身建筑感，与双褶卡其裤形成平衡 H/A 轮廓。' },
      color: { label: '色彩逻辑', score: 93, note: '雾霾蓝 + 天蓝 + 白 T + 卡其，冷暖对撞高级清爽。' },
      layering: { label: '层次露出', score: 91, note: '三层明度由外向内逐级提亮。' },
      texture: { label: '材质反差', score: 92, note: '重磅帆布 × 牛津纺 × 斜纹卡其 × 皮革德比。' },
      context: { label: '体态气象', score: 91, note: '春秋通勤与约会零违和。' },
    },
    headline: '硬挺帆布瞬间撑起肩胸，雾蓝撞卡其清爽利落拿 S。',
  },
  color_ratio: {
    base: [{ name: '卡其', hex: '#C2B194', ratio: 0.42 }],
    bridge: [{ name: '雾霾蓝', hex: '#61778E', ratio: 0.34 }],
    accent: [{ name: '纯白', hex: '#F7F5F0', ratio: 0.24 }],
    temp: 'bridged',
  },
  anchors: { A1: 'warn', A2: 'pass', A3: 'pass', A4: 'pass' },
  references: [
    {
      card_id: 'AN-04',
      title: '偏瘦骨架外挺内松三层叠穿',
      image: '/anatomy-media/AN-04_diagram.png',
      license: 'redrawn',
      matched_on: ['微落肩硬挺外层', '明度递进叠穿', '双褶直筒托底'],
      comparison_note: '瘦体型靠外层面料硬度“借肩宽”，再用下摆 2cm 白边切出比例。',
    },
  ],
  wear_actions: ['帆布夹克敞开穿，牛津衬衫解开最上两颗扣露白 T', '白 T 下摆露出 2cm 干净水平边'],
  evidence: {
    observed: ['3:4 示范平铺与单品结构参数', '偏瘦体型肩宽借力规则'],
    inferred: ['实际肩缝偏移量需按实测肩宽确认'],
  },
  item_ids: ['demo_s_cardigan', 'demo_s_ox_shirt', 'demo_s_wht_tee', 'demo_s_khaki', 'demo_s_derby'],
}

const CRITIQUE_STOCKY: CritiqueResult = {
  version: '2.0.0',
  critique_id: 'demo_stocky_01',
  mode: 'demo_precomputed',
  evidence_level: 'flatlay',
  asset_quality: 'demo_illustrations',
  archetype_id: 'retro_stocky',
  overall: 84,
  grade: 'A',
  headline: '深橄榄与蓝棕格纹复古味极正，但裤色偏浅腰线模糊，换深藏青立瘦一圈。',
  dims: {
    silhouette: { label: '轮廓几何', score: 84, note: '敞开短夹克切出纵向线条，但下身收束力不足。' },
    color: { label: '色彩逻辑', score: 83, note: '深橄榄与蓝棕格纹天然同源，下半身收深会更显利落。' },
    layering: { label: '层次露出', score: 86, note: '格纹衬衫压在中层只露 20% 面积，不显杂乱。' },
    texture: { label: '材质反差', score: 89, note: '粗帆布 × 格纹棉 × 皮革短靴，复古质感扎实。' },
    context: { label: '体态气象', score: 82, note: '微壮体型需要深色垂直延伸拉长腿部视觉。' },
  },
  fatal: [
    {
      code: 'C2',
      severity: 2,
      bbox: [0.30, 0.44, 0.40, 0.16],
      region: 'waistline',
      seen: '外短夹克与中层格纹交界处横向色块分散，腰腹被横向切割',
      why: '微壮体型切忌腹部出现多段横向截断，需用深色高腰裤垂直拉长',
      rule_ids: ['L02', 'T04', 'V03'],
    },
  ],
  one_fix: {
    action: 'swap',
    target_item_id: 'demo_r_cord',
    replacement_item_id: 'demo_r_navy_tr',
    instruction: '换上深藏青高腰垂感直筒裤，并与格纹中蓝调形成上下呼应。',
    expected_delta: 8,
  },
  after: {
    item_ids: ['demo_r_olive', 'demo_r_check', 'demo_r_offwhite', 'demo_r_navy_tr', 'demo_r_boot'],
    items: [],
    overall: 92,
    grade: 'S',
    dims: {
      silhouette: { label: '轮廓几何', score: 92, note: '敞开双纵线 + 垂感直落裤腿，重心上提且利落显高。' },
      color: { label: '色彩逻辑', score: 93, note: '蓝棕格纹桥接深橄榄与深藏青，低饱和显贵。' },
      layering: { label: '层次露出', score: 91, note: '格纹只露领口与门襟内侧，克制耐看。' },
      texture: { label: '材质反差', score: 92, note: '粗帆布 × 细腻垂感西裤 × 厚底皮靴。' },
      context: { label: '体态气象', score: 92, note: '完美弱化腰腹存在感，突出复古沉稳气场。' },
    },
    headline: '格纹精准桥接深橄榄与深藏青，垂感直筒立显修长拿 S。',
  },
  color_ratio: {
    base: [{ name: '深藏青', hex: '#1F293A', ratio: 0.45 }],
    bridge: [{ name: '深橄榄', hex: '#3F4A3C', ratio: 0.35 }],
    accent: [{ name: '蓝棕格纹', hex: '#6A655C', ratio: 0.2 }],
    temp: 'bridged',
  },
  anchors: { A1: 'pass', A2: 'warn', A3: 'pass', A4: 'pass' },
  references: [
    {
      card_id: 'AN-07',
      title: '微壮体型纵线切割与格纹桥接法',
      image: '/anatomy-media/AN-07_diagram.png',
      license: 'redrawn',
      matched_on: ['外套敞开拉纵线', '格纹小面积桥接', '深色高腰垂感裤'],
      comparison_note: '利用外套敞开的垂直暗槽藏住腰腹宽度，格纹作为冷暖桥梁只露 15–20%。',
    },
  ],
  wear_actions: ['短夹克务必敞开，拉出垂直中轴显瘦通道', '格纹衬衫扣到胸口上方两颗，内露一小角暖米白 T 提亮颈部'],
  evidence: {
    observed: ['3:4 示范平铺与单品结构参数', '微壮体型纵线修饰规则'],
    inferred: ['腰腹实际余量与裤腰舒适度需镜前实测'],
  },
  item_ids: ['demo_r_olive', 'demo_r_check', 'demo_r_offwhite', 'demo_r_cord', 'demo_r_boot'],
}

export const LOCAL_DEMO_ARCHETYPES: DemoArchetype[] = [
  {
    archetype_id: 'broad_athletic',
    label: '182/84 宽肩倒三角',
    height_cm: 182,
    weight_kg: 84,
    tagline: '收着的荷尔蒙 · 正肩短宽 × 高对比提亮',
    summary: '宽肩厚胸 + 偏细腰臀 + 干净清秀五官。忌落肩臃肿与学生气叠穿，用正肩短夹克、V 口呼吸感与重磅直筒放大反差。',
    palette: [
      { name: '深棕', hex: '#3F2C22', ratio: 0.35 },
      { name: '深藏青', hex: '#1C2638', ratio: 0.3 },
      { name: '本白', hex: '#EFECE2', ratio: 0.25 },
      { name: '冰川蓝', hex: '#A8CBE0', ratio: 0.1 },
    ],
    style_cards: [
      { title: '意式硬朗松弛', desc: '深棕磨砂皮 + 1.5cm 白领边 + 本白 14oz 直筒牛仔' },
      { title: '海军条纹高对比', desc: '深藏青白明线夹克 + 冰蓝领条纹 Polo 全扎腰' },
      { title: '冷峻全黑局部提亮', desc: '正肩黑夹克 + 黑细针织 + 钴蓝/银饰单焦点' },
    ],
    items: DEMO_ITEMS_BROAD,
    looks: [
      {
        look_id: 'look_broad_1',
        title: '深棕磨砂 × 黑叠黑诊断案例',
        item_ids: ['demo_b_suede', 'demo_b_blk_knit', 'demo_b_blk_tee', 'demo_b_ecru_jeans', 'demo_b_samba'],
        critique: CRITIQUE_BROAD,
      },
      {
        look_id: 'look_broad_2',
        title: '深藏青白明线 × 冰蓝条纹 Polo',
        item_ids: ['demo_b_navy_jkt', 'demo_b_stripe_polo', 'demo_b_ecru_jeans', 'demo_b_samba'],
      },
      {
        look_id: 'look_broad_3',
        title: '深棕短夹克 × 炭灰垂感西裤',
        item_ids: ['demo_b_suede', 'demo_b_wht_tee', 'demo_b_charcoal_tr', 'demo_b_boot'],
      },
    ],
    featured_critique: CRITIQUE_BROAD,
  },
  {
    archetype_id: 'slim_clean',
    label: '172/60 清爽偏瘦骨架',
    height_cm: 172,
    weight_kg: 60,
    tagline: '外挺内松 · 明度阶梯增厚肩胸',
    summary: '肩宽偏窄、四肢修长。需要微落肩硬挺面料在外层“借骨架”，再用由外向内逐级提亮的三层露边营造清爽少年感。',
    palette: [
      { name: '雾霾蓝', hex: '#61778E', ratio: 0.35 },
      { name: '卡其', hex: '#C2B194', ratio: 0.35 },
      { name: '天蓝', hex: '#B9CFE3', ratio: 0.18 },
      { name: '纯白', hex: '#F7F5F0', ratio: 0.12 },
    ],
    style_cards: [
      { title: '清爽学院明度阶梯', desc: '雾霾蓝帆布夹克 + 天蓝牛津纺 + 2cm 白 T 下摆' },
      { title: '暖灰针织松弛通勤', desc: '燕麦粗针开衫 + 纯白重磅 T + 深靛蓝直筒牛仔' },
    ],
    items: DEMO_ITEMS_SLIM,
    looks: [
      {
        look_id: 'look_slim_1',
        title: '针织塌肩诊断案例',
        item_ids: ['demo_s_cardigan', 'demo_s_ox_shirt', 'demo_s_wht_tee', 'demo_s_khaki', 'demo_s_derby'],
        critique: CRITIQUE_SLIM,
      },
      {
        look_id: 'look_slim_2',
        title: '雾霾蓝帆布 × 原色直筒',
        item_ids: ['demo_s_canvas', 'demo_s_wht_tee', 'demo_s_indigo', 'demo_s_sneaker'],
      },
    ],
    featured_critique: CRITIQUE_SLIM,
  },
  {
    archetype_id: 'retro_stocky',
    label: '176/78 复古微壮体态',
    height_cm: 176,
    weight_kg: 78,
    tagline: '纵线切割 · 低饱和复古工装',
    summary: '上半身敦实、腰腹略有肉感。拒绝紧绷圆领与横向多段截断，用直身敞开外套 + 格纹小面积桥接 + 深色高腰垂感裤拉长比例。',
    palette: [
      { name: '深藏青', hex: '#1F293A', ratio: 0.4 },
      { name: '深橄榄', hex: '#3F4A3C', ratio: 0.32 },
      { name: '深咖', hex: '#4A3A30', ratio: 0.18 },
      { name: '暖米白', hex: '#EFEAE0', ratio: 0.1 },
    ],
    style_cards: [
      { title: '英伦复古纵线工装', desc: '深橄榄底特律敞开 + 蓝棕细格纹 + 深藏青高腰垂感裤' },
      { title: '冷峻炭黑大衣结构', desc: '炭黑硬挺大衣敞开 + 深海蓝 V 领 + 黑皮短靴' },
    ],
    items: DEMO_ITEMS_STOCKY,
    looks: [
      {
        look_id: 'look_stocky_1',
        title: '深橄榄复古腰线诊断案例',
        item_ids: ['demo_r_olive', 'demo_r_check', 'demo_r_offwhite', 'demo_r_cord', 'demo_r_boot'],
        critique: CRITIQUE_STOCKY,
      },
      {
        look_id: 'look_stocky_2',
        title: '炭黑大衣 × 深海蓝 V 领',
        item_ids: ['demo_r_coat', 'demo_r_vknit', 'demo_r_offwhite', 'demo_r_navy_tr', 'demo_r_boot'],
      },
    ],
    featured_critique: CRITIQUE_STOCKY,
  },
]

export function buildLocalStyleCard(input: OnboardingInput): StyleCard {
  const map: Record<OnboardingInput['build'], ArchetypeId> = {
    inverted: 'broad_athletic',
    h_slim: 'slim_clean',
    o_stocky: 'retro_stocky',
  }
  const archId = map[input.build] ?? 'broad_athletic'
  const arch = LOCAL_DEMO_ARCHETYPES.find((a) => a.archetype_id === archId) ?? LOCAL_DEMO_ARCHETYPES[0]
  const contrastNote =
    input.contrast === 'high'
      ? '高对比冷白五官 · 靠脸敢用纯白 / 冰蓝 / 纯黑拉出利落锐度'
      : input.contrast === 'low'
        ? '低对比柔和五官 · 选燕麦 / 雾蓝 / 卡其等莫兰迪低饱和过渡'
        : '中对比自然五官 · 用大地色系叠一层微亮领口做缓冲'

  return {
    archetype_id: archId,
    style_title: `${arch.label.split(' ')[1] || arch.label} · ${input.styles[0] || '高级松弛男装'}`,
    subtitle: `${input.height_cm}cm / ${input.weight_kg}kg · ${contrastNote}`,
    palette: arch.palette,
    formulas: arch.style_cards.map((c) => `${c.title}：${c.desc}`),
    dos:
      archId === 'broad_athletic'
        ? ['选正肩短宽外套，肩峰落点误差 ±1cm', '内搭领口留 1.5–3cm 浅色提亮锚点', '下装选 13.5oz+ 重磅直筒自然垂落']
        : archId === 'slim_clean'
          ? ['外层选重磅帆布 / 粗呢微落肩 2–3cm 撑骨架', '利用白 T 下摆露 2cm 做层次与比例分割', '下装双褶直筒托住上身量感']
          : ['外层直身硬挺务必敞开，用垂直门襟显瘦', '中层选细格纹或 V 领只露 15–20% 面积', '下装用深色高腰垂感直筒一通到底'],
    donts:
      archId === 'broad_athletic'
        ? ['避免大落肩 oversize 卫衣抹平倒三角', '避免胸口暗叠暗（ΔL* < 6）让视觉掉到裤腿', '避免大腿侧边膨胀的多袋工装裤']
        : archId === 'slim_clean'
          ? ['避免贴身薄针织单穿显单薄', '避免上下同深色无露边压身高']
          : ['避免腰腹处出现多层横向叠边截断', '避免紧身窄脚裤放大上身厚重感'],
    reference_diagram_url: arch.featured_critique?.references[0]?.image ?? null,
    featured_critique: arch.featured_critique,
    local: true,
  }
}

export function buildLocalDemoCritique(archetypeId: ArchetypeId, itemIds: string[]): CritiqueResult {
  const arch = LOCAL_DEMO_ARCHETYPES.find((a) => a.archetype_id === archetypeId) ?? LOCAL_DEMO_ARCHETYPES[0]
  const base = arch.featured_critique ?? CRITIQUE_BROAD
  const chosen = itemIds.map((id) => arch.items.find((x) => x.id === id)).filter((x): x is Item => !!x)
  const hasWhite = chosen.some((i) => i.id.includes('wht') || i.id.includes('polo') || i.id.includes('offwhite'))
  const isAlreadyFixed = base.after?.item_ids.length
    ? base.after.item_ids.every((id) => itemIds.includes(id))
    : hasWhite && chosen.length >= 4

  if (isAlreadyFixed && base.after) {
    return {
      ...base,
      critique_id: `demo_${archetypeId}_s`,
      overall: base.after.overall,
      grade: base.after.grade,
      headline: base.after.headline,
      dims: { ...base.dims, ...(base.after.dims as CritiqueResult['dims']) },
      fatal: [],
      one_fix: null,
      after: null,
      item_ids: itemIds,
      local_note: '离线预计算体验结果（启动本地后端后可体验完整引擎与 VLM 真看图）',
    }
  }
  return {
    ...base,
    item_ids: itemIds.length ? itemIds : base.item_ids,
    local_note: '离线预计算体验结果（启动本地后端后可体验完整引擎与 VLM 真看图）',
  }
}
