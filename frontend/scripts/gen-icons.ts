/**
 * Generates the PWA monogram icons (icon-192.png / icon-512.png) with zero
 * dependencies: signed-distance-field rasterisation + a tiny PNG encoder.
 *
 * Motif: a fine paper-white hanger on a deep cocoa → charcoal field,
 * framed by a hairline matte-gold border and a short gold underline.
 *   bun scripts/gen-icons.ts
 */
import { deflateSync } from 'node:zlib'
import { mkdirSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

type RGB = [number, number, number]
const COCOA: RGB = [0x5c, 0x3d, 0x2e]
const INK: RGB = [0x14, 0x13, 0x12]
const PAPER: RGB = [0xef, 0xe7, 0xda]
const GOLD: RGB = [0x9b, 0x77, 0x48]

const mix = (a: RGB, b: RGB, t: number): RGB => [
  a[0] + (b[0] - a[0]) * t,
  a[1] + (b[1] - a[1]) * t,
  a[2] + (b[2] - a[2]) * t,
]
const clamp01 = (v: number) => Math.min(1, Math.max(0, v))

function segDist(px: number, py: number, ax: number, ay: number, bx: number, by: number) {
  const dx = bx - ax
  const dy = by - ay
  const t = clamp01(((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy))
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy))
}

/** Hook arc: circle centre (cx,cy) radius r, gap between angles g0..g1 (degrees, y-down). */
function arcDist(px: number, py: number, cx: number, cy: number, r: number, g0: number, g1: number) {
  const a = (Math.atan2(py - cy, px - cx) * 180) / Math.PI
  const inGap = a > g0 && a < g1
  if (!inGap) return Math.abs(Math.hypot(px - cx, py - cy) - r)
  const e = (deg: number) => {
    const rad = (deg * Math.PI) / 180
    return Math.hypot(px - (cx + r * Math.cos(rad)), py - (cy + r * Math.sin(rad)))
  }
  return Math.min(e(g0), e(g1))
}

function roundRectStrokeDist(px: number, py: number, inset: number, radius: number) {
  // distance to the outline of a rounded rectangle spanning [inset, 1-inset]
  const hx = 0.5 - inset
  const qx = Math.abs(px - 0.5) - (hx - radius)
  const qy = Math.abs(py - 0.5) - (hx - radius)
  const outside = Math.hypot(Math.max(qx, 0), Math.max(qy, 0))
  const inside = Math.min(Math.max(qx, qy), 0)
  return Math.abs(outside + inside - radius)
}

function hangerDist(x: number, y: number) {
  const cx = 0.5
  const hookC = 0.335
  const r = 0.056
  const neckTop = hookC + r
  const apex = 0.435
  const left: [number, number] = [0.255, 0.6]
  const right: [number, number] = [0.745, 0.6]
  return Math.min(
    arcDist(x, y, cx, hookC, r, 90, 165),
    segDist(x, y, cx, neckTop, cx, apex),
    segDist(x, y, cx, apex, left[0], left[1]),
    segDist(x, y, cx, apex, right[0], right[1]),
    segDist(x, y, left[0], left[1], right[0], right[1]),
  )
}

function render(size: number): Uint8Array {
  const out = new Uint8Array(size * size * 4)
  const SS = 4
  const stroke = 0.0165 // half-width of hanger stroke (normalised)
  const goldHalf = 0.0042
  for (let j = 0; j < size; j++) {
    for (let i = 0; i < size; i++) {
      let r = 0
      let g = 0
      let b = 0
      for (let sj = 0; sj < SS; sj++) {
        for (let si = 0; si < SS; si++) {
          const x = (i + (si + 0.5) / SS) / size
          const y = (j + (sj + 0.5) / SS) / size
          // background: diagonal cocoa → ink with a soft top-left glow
          const diag = clamp01((x + y) / 2)
          let col = mix(COCOA, INK, Math.pow(diag, 0.85))
          const glow = clamp01(1 - Math.hypot(x - 0.28, y - 0.22) / 0.75)
          col = mix(col, [0x7a, 0x55, 0x40], glow * glow * 0.35)
          // hairline gold frame (inside maskable safe zone)
          if (roundRectStrokeDist(x, y, 0.135, 0.07) < goldHalf) col = mix(col, GOLD, 0.85)
          // gold underline accent
          if (segDist(x, y, 0.43, 0.705, 0.57, 0.705) < goldHalf * 1.25) col = GOLD
          // hanger
          if (hangerDist(x, y) < stroke) col = PAPER
          r += col[0]
          g += col[1]
          b += col[2]
        }
      }
      const n = SS * SS
      const o = (j * size + i) * 4
      out[o] = Math.round(r / n)
      out[o + 1] = Math.round(g / n)
      out[o + 2] = Math.round(b / n)
      out[o + 3] = 255
    }
  }
  return out
}

/* ── minimal PNG encoder ── */
const CRC_TABLE = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) {
    let c = n
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1
    t[n] = c >>> 0
  }
  return t
})()
function crc32(buf: Uint8Array) {
  let c = 0xffffffff
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8)
  return (c ^ 0xffffffff) >>> 0
}
function chunk(type: string, data: Uint8Array) {
  const out = new Uint8Array(12 + data.length)
  const dv = new DataView(out.buffer)
  dv.setUint32(0, data.length)
  for (let i = 0; i < 4; i++) out[4 + i] = type.charCodeAt(i)
  out.set(data, 8)
  dv.setUint32(8 + data.length, crc32(out.subarray(4, 8 + data.length)))
  return out
}
function encodePng(rgba: Uint8Array, size: number) {
  const ihdr = new Uint8Array(13)
  const dv = new DataView(ihdr.buffer)
  dv.setUint32(0, size)
  dv.setUint32(4, size)
  ihdr[8] = 8 // bit depth
  ihdr[9] = 6 // RGBA
  const raw = new Uint8Array((size * 4 + 1) * size)
  for (let y = 0; y < size; y++) {
    raw[y * (size * 4 + 1)] = 0
    raw.set(rgba.subarray(y * size * 4, (y + 1) * size * 4), y * (size * 4 + 1) + 1)
  }
  const idat = deflateSync(raw, { level: 9 })
  const sig = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10])
  const parts = [sig, chunk('IHDR', ihdr), chunk('IDAT', new Uint8Array(idat)), chunk('IEND', new Uint8Array())]
  const total = parts.reduce((s, p) => s + p.length, 0)
  const png = new Uint8Array(total)
  let off = 0
  for (const p of parts) {
    png.set(p, off)
    off += p.length
  }
  return png
}

const here = dirname(fileURLToPath(import.meta.url))
const publicDir = join(here, '..', 'public')
mkdirSync(publicDir, { recursive: true })
for (const size of [192, 512]) {
  const file = join(publicDir, `icon-${size}.png`)
  writeFileSync(file, encodePng(render(size), size))
  console.log(`✓ icon-${size}.png`)
}
