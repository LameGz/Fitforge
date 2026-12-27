/* ──────────────────────────────────────────────────────────────
 * Original, public-safe flat-lay garment illustrations (pure SVG).
 * Used by the promo demo sandbox whenever the backend is unreachable,
 * so the public PWA never needs a single private photo.
 * ────────────────────────────────────────────────────────────── */

export type GarmentKind =
  | 'tee'
  | 'polo'
  | 'knit'
  | 'cardigan'
  | 'shirt'
  | 'jacket'
  | 'trousers'
  | 'wide'
  | 'tapered'
  | 'sneaker'
  | 'derby'
  | 'boot'

export interface GarmentStyle {
  color: string
  accent?: string
  /** pattern overlay */
  pattern?: 'stripe' | 'check' | 'cord' | 'none'
  /** contrast stitching colour */
  stitch?: string
  sole?: string
}

const shade = (hex: string, k: number) => {
  const h = hex.replace('#', '')
  const v = h.length === 3 ? h.split('').map((c) => c + c).join('') : h
  const num = parseInt(v.slice(0, 6), 16)
  const ch = [(num >> 16) & 255, (num >> 8) & 255, num & 255].map((c) =>
    Math.round(k < 0 ? c * (1 + k) : c + (255 - c) * k),
  )
  return `#${ch.map((c) => c.toString(16).padStart(2, '0')).join('')}`
}

export function luminance(hex: string): number {
  const h = hex.replace('#', '')
  const v = h.length === 3 ? h.split('').map((c) => c + c).join('') : h
  const num = parseInt(v.slice(0, 6), 16)
  const [r, g, b] = [(num >> 16) & 255, (num >> 8) & 255, num & 255].map((c) => {
    const x = c / 255
    return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4
  })
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b
  // CIE L*
  return y > 0.008856 ? 116 * Math.cbrt(y) - 16 : 903.3 * y
}

const BODY: Record<string, string> = {
  tee: 'M68 34 Q100 50 132 34 L174 54 L162 94 L142 86 L142 222 Q100 230 58 222 L58 86 L38 94 L26 54 Z',
  longsleeve:
    'M68 30 Q100 46 132 30 L170 48 Q184 124 186 200 L164 204 L146 96 L146 222 Q100 230 54 222 L54 96 L36 204 L14 200 Q16 124 30 48 Z',
  jacket:
    'M66 28 Q100 40 134 28 L174 46 Q188 122 190 196 L166 200 L150 96 L150 200 L104 200 L100 60 L96 200 L50 200 L50 96 L34 200 L10 196 Q12 122 26 46 Z',
  trousers: 'M56 18 L144 18 L150 232 L110 232 L100 78 L90 232 L50 232 Z',
  wide: 'M54 18 L146 18 L160 232 L106 232 L100 84 L94 232 L40 232 Z',
  tapered: 'M54 18 L146 18 L138 150 L130 232 L106 232 L100 84 L94 232 L70 232 L62 150 Z',
}

function patternDefs(id: string, st: GarmentStyle) {
  const a = st.accent ?? shade(st.color, 0.35)
  if (st.pattern === 'stripe')
    return `<pattern id="p${id}" width="200" height="14" patternUnits="userSpaceOnUse"><rect width="200" height="14" fill="${st.color}"/><rect y="9" width="200" height="3" fill="${a}" opacity=".85"/></pattern>`
  if (st.pattern === 'check')
    return `<pattern id="p${id}" width="22" height="22" patternUnits="userSpaceOnUse"><rect width="22" height="22" fill="${st.color}"/><rect width="22" height="5" fill="${a}" opacity=".55"/><rect width="5" height="22" fill="${a}" opacity=".55"/><rect x="13" width="2" height="22" fill="${shade(st.color, -0.35)}" opacity=".6"/></pattern>`
  if (st.pattern === 'cord')
    return `<pattern id="p${id}" width="6" height="200" patternUnits="userSpaceOnUse"><rect width="6" height="200" fill="${st.color}"/><rect width="2" height="200" fill="${shade(st.color, -0.18)}"/></pattern>`
  return ''
}

function wrap(id: string, w: number, h: number, vb: string, defs: string, body: string) {
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${vb}">` +
    `<defs><linearGradient id="g${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".22"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".16"/></linearGradient>${defs}</defs>` +
    body +
    `</svg>`
  )
}

export function garmentSvg(kind: GarmentKind, st: GarmentStyle, id = Math.random().toString(36).slice(2, 7)): string {
  const fill = st.pattern && st.pattern !== 'none' ? `url(#p${id})` : st.color
  const edge = shade(st.color, -0.32)
  const defs = patternDefs(id, st)
  const sheen = (d: string) => `<path d="${d}" fill="url(#g${id})"/>`
  const main = (d: string) => `<path d="${d}" fill="${fill}" stroke="${edge}" stroke-width="2" stroke-linejoin="round"/>`
  let body = ''
  switch (kind) {
    case 'tee':
      body = main(BODY.tee) + sheen(BODY.tee) + `<path d="M80 38 Q100 56 120 38" fill="none" stroke="${edge}" stroke-width="3"/>`
      break
    case 'polo': {
      const collar = st.accent ?? shade(st.color, 0.4)
      body =
        main(BODY.tee) +
        sheen(BODY.tee) +
        `<path d="M70 34 L100 62 L84 70 L62 44 Z M130 34 L100 62 L116 70 L138 44 Z" fill="${collar}" stroke="${edge}" stroke-width="1.6"/>` +
        `<path d="M100 62 L100 104" stroke="${edge}" stroke-width="2"/><circle cx="100" cy="76" r="2.6" fill="${edge}"/><circle cx="100" cy="92" r="2.6" fill="${edge}"/>`
      break
    }
    case 'knit':
      body =
        main(BODY.longsleeve) +
        sheen(BODY.longsleeve) +
        `<path d="M78 34 Q100 54 122 34" fill="none" stroke="${edge}" stroke-width="5"/>` +
        `<path d="M56 210 L144 210 M56 216 L144 216" stroke="${edge}" stroke-width="1.4" opacity=".7"/>` +
        `<path d="M18 190 L36 193 M164 193 L182 190" stroke="${edge}" stroke-width="2" opacity=".7"/>`
      break
    case 'cardigan':
      body =
        main(BODY.longsleeve) +
        sheen(BODY.longsleeve) +
        `<path d="M76 32 L100 120 L124 32" fill="none" stroke="${edge}" stroke-width="3"/>` +
        `<path d="M100 120 L100 224" stroke="${edge}" stroke-width="2.4"/>` +
        [140, 162, 184, 206].map((y) => `<circle cx="104" cy="${y}" r="3" fill="${st.accent ?? shade(st.color, 0.5)}"/>`).join('')
      break
    case 'shirt': {
      const c = st.accent ?? shade(st.color, 0.25)
      body =
        main(BODY.longsleeve) +
        sheen(BODY.longsleeve) +
        `<path d="M72 30 L100 54 L86 66 L64 40 Z M128 30 L100 54 L114 66 L136 40 Z" fill="${c}" stroke="${edge}" stroke-width="1.6"/>` +
        `<path d="M100 54 L100 224" stroke="${edge}" stroke-width="1.6"/>` +
        [80, 108, 136, 164, 192].map((y) => `<circle cx="100" cy="${y}" r="2.4" fill="${shade(st.color, 0.6)}" stroke="${edge}" stroke-width=".8"/>`).join('')
      break
    }
    case 'jacket': {
      const inner = st.accent ?? '#EFECE2'
      const stitch = st.stitch ? `stroke="${st.stitch}" stroke-dasharray="4 3" stroke-width="1.4" fill="none"` : ''
      body =
        `<path d="M86 34 L100 70 L114 34 Z" fill="${inner}"/>` +
        main(BODY.jacket) +
        sheen(BODY.jacket) +
        `<path d="M66 28 L96 80 L80 92 L58 44 Z M134 28 L104 80 L120 92 L142 44 Z" fill="${shade(st.color, -0.12)}" stroke="${edge}" stroke-width="1.6"/>` +
        (stitch ? `<path d="M56 186 L94 186 M106 186 L144 186 M54 100 L54 180 M146 100 L146 180" ${stitch}/>` : '') +
        `<rect x="62" y="132" width="24" height="18" rx="2" fill="none" stroke="${edge}" stroke-width="1.4"/><rect x="114" y="132" width="24" height="18" rx="2" fill="none" stroke="${edge}" stroke-width="1.4"/>`
      break
    }
    case 'trousers':
    case 'wide':
    case 'tapered': {
      const d = BODY[kind]
      body =
        main(d) +
        sheen(d) +
        `<rect x="${kind === 'trousers' ? 56 : 54}" y="18" width="${kind === 'trousers' ? 88 : 92}" height="14" fill="${shade(st.color, -0.1)}" stroke="${edge}" stroke-width="1.6"/>` +
        `<path d="M100 32 L100 70" stroke="${edge}" stroke-width="1.6"/>` +
        `<path d="M76 40 Q72 140 ${kind === 'tapered' ? 82 : 70} 226 M124 40 Q128 140 ${kind === 'tapered' ? 118 : 130} 226" stroke="${shade(st.color, 0.2)}" stroke-width="1.2" fill="none" opacity=".7"/>`
      break
    }
    case 'sneaker': {
      const sole = st.sole ?? '#F4F1EA'
      const d = 'M14 120 Q22 82 62 80 L104 70 Q126 68 144 92 Q178 100 186 122 L186 132 L14 132 Z'
      body =
        main(d) +
        sheen(d) +
        `<rect x="12" y="130" width="176" height="16" rx="7" fill="${sole}" stroke="${edge}" stroke-width="1.6"/>` +
        `<path d="M64 112 L92 84 M78 116 L106 88 M92 120 L120 92" stroke="${st.accent ?? sole}" stroke-width="6" stroke-linecap="round"/>` +
        `<path d="M100 76 L116 96 M108 72 L124 92" stroke="${shade(st.color, 0.5)}" stroke-width="1.6"/>`
      return toUri(wrap(id, 200, 120, '0 50 200 120', defs, body))
    }
    case 'derby': {
      const d = 'M16 124 Q20 92 58 88 L112 80 Q140 80 156 100 Q184 108 186 126 L186 134 L16 134 Z'
      body =
        main(d) +
        sheen(d) +
        `<rect x="14" y="132" width="174" height="10" rx="4" fill="${shade(st.color, -0.45)}"/>` +
        `<path d="M96 84 Q112 96 128 90" fill="none" stroke="${edge}" stroke-width="1.6"/><path d="M104 86 L108 96 M114 86 L118 95" stroke="${shade(st.color, 0.4)}" stroke-width="1.4"/>`
      return toUri(wrap(id, 200, 110, '0 56 200 110', defs, body))
    }
    case 'boot': {
      const d = 'M40 30 L104 30 L106 96 Q150 98 176 116 Q186 124 186 134 L186 142 L22 142 L24 104 Q30 70 40 30 Z'
      body =
        main(d) +
        sheen(d) +
        `<rect x="20" y="140" width="168" height="14" rx="4" fill="${st.sole ?? shade(st.color, -0.5)}"/>` +
        [44, 60, 76].map((y) => `<path d="M90 ${y} L106 ${y + 4}" stroke="${shade(st.color, 0.45)}" stroke-width="2"/>`).join('') +
        `<path d="M40 30 L104 30" stroke="${edge}" stroke-width="3"/>`
      return toUri(wrap(id, 200, 160, '0 10 200 160', defs, body))
    }
  }
  return toUri(wrap(id, 200, 240, '0 0 200 240', defs, body))
}

function toUri(svg: string) {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}
