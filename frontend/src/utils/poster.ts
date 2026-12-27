import QRCode from 'qrcode'
import type { Item, Placement, Swatch } from '@/types'
import type { CritiqueResult } from '@/types/v2'
import { DIM_ORDER, flattenColorRatio, gradeColor, roast, shareUrlFor } from './critique'
import { cutoutOf } from './catalog'

export const POSTER_W = 1080
export const POSTER_H = 1440
/** Garment base width as a fraction of canvas width (matches OutfitCanvas). */
export const PIECE_BASE = 0.43

function loadImage(src: string): Promise<HTMLImageElement | null> {
  return new Promise((resolve) => {
    if (!src) return resolve(null)
    const img = new Image()
    img.crossOrigin = 'anonymous'
    img.decoding = 'async'
    img.onload = () => resolve(img)
    img.onerror = () => resolve(null)
    img.src = src
  })
}

export interface PosterInput {
  placements: Placement[]
  itemById: (id: string) => Item | undefined
  title: string
  colors?: Swatch[] | null
  score?: number | null
  subtitle?: string
}

export async function renderPoster(input: PosterInput): Promise<Blob> {
  const W = POSTER_W
  const H = POSTER_H
  const cvs = document.createElement('canvas')
  cvs.width = W
  cvs.height = H
  const ctx = cvs.getContext('2d')
  if (!ctx) throw new Error('浏览器不支持 Canvas 导出')
  try {
    await document.fonts?.ready
  } catch {
    /* ignore */
  }

  // gallery paper backdrop
  const g = ctx.createRadialGradient(W * 0.5, H * 0.42, 40, W * 0.5, H * 0.5, H * 0.78)
  g.addColorStop(0, '#FBFAF6')
  g.addColorStop(0.6, '#F4F1EA')
  g.addColorStop(1, '#ECE8DF')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, H)

  // hairline frame
  ctx.strokeStyle = 'rgba(20,19,18,0.10)'
  ctx.lineWidth = 2
  ctx.strokeRect(36, 36, W - 72, H - 72)

  const serif = "'Cormorant Garamond','Noto Serif SC','Songti SC',serif"
  const sans = "'Inter','PingFang SC','Microsoft YaHei',sans-serif"
  const mono = "'JetBrains Mono','SF Mono',Consolas,monospace"

  // masthead
  ctx.fillStyle = '#141312'
  ctx.textBaseline = 'alphabetic'
  ctx.font = `600 22px ${sans}`
  drawTracked(ctx, 'FITFORGE · ATELIER', 72, 96, 6)
  ctx.font = `400 20px ${mono}`
  ctx.fillStyle = '#6F6A63'
  ctx.textAlign = 'right'
  const d = new Date()
  ctx.fillText(
    `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`,
    W - 72,
    96,
  )
  ctx.textAlign = 'left'

  // garments
  const sorted = [...input.placements].sort((a, b) => a.z - b.z)
  const images = await Promise.all(
    sorted.map(async (p) => {
      const item = input.itemById(p.item_id)
      return { p, item, img: item ? await loadImage(cutoutOf(item)) : null }
    }),
  )
  for (const { p, item, img } of images) {
    if (!img || !item) continue
    const drawW = W * PIECE_BASE * p.scale
    const drawH = (img.naturalHeight / img.naturalWidth) * drawW
    ctx.save()
    ctx.translate(p.x * W, p.y * H)
    ctx.rotate((p.rotation * Math.PI) / 180)
    ctx.shadowColor = 'rgba(40,30,20,0.20)'
    ctx.shadowBlur = 34
    ctx.shadowOffsetY = 16
    ctx.drawImage(img, -drawW / 2, -drawH / 2, drawW, drawH)
    ctx.restore()
  }

  // footer panel
  const footY = H - 196
  ctx.fillStyle = 'rgba(246,244,239,0.88)'
  ctx.fillRect(37, footY - 24, W - 74, 196 - 13)
  ctx.fillStyle = 'rgba(20,19,18,0.10)'
  ctx.fillRect(72, footY - 24, W - 144, 1.5)

  ctx.fillStyle = '#141312'
  ctx.font = `500 50px ${serif}`
  ctx.fillText(truncate(ctx, input.title || 'Untitled Look', W - 380), 72, footY + 40)
  if (input.subtitle) {
    ctx.font = `400 20px ${sans}`
    ctx.fillStyle = '#6F6A63'
    ctx.fillText(truncate(ctx, input.subtitle, W - 380), 72, footY + 76)
  }

  if (typeof input.score === 'number') {
    ctx.textAlign = 'right'
    ctx.fillStyle = '#141312'
    ctx.font = `500 76px ${serif}`
    ctx.fillText(String(Math.round(input.score)), W - 72, footY + 48)
    ctx.textAlign = 'left'
    ctx.font = `600 14px ${sans}`
    ctx.fillStyle = '#9B7748'
    drawTracked(ctx, 'STYLE SCORE', W - 72 - measureTracked(ctx, 'STYLE SCORE', 3), footY + 76, 3)
  }

  // worn-colour strip
  const colors = input.colors ?? []
  if (colors.length) {
    const x0 = 72
    const y0 = footY + 104
    const total = W - 144
    let x = x0
    const sum = colors.reduce((s, c) => s + (c.ratio ?? 0), 0) || 1
    colors.forEach((c) => {
      const w = ((c.ratio ?? 0) / sum) * total
      ctx.fillStyle = c.hex
      ctx.fillRect(x, y0, Math.max(2, w - 3), 10)
      x += w
    })
    ctx.font = `400 16px ${sans}`
    let lx = x0
    colors.slice(0, 6).forEach((c) => {
      const label = `${c.name} ${Math.round((c.ratio ?? 0) * 100)}%`
      ctx.fillStyle = c.hex
      ctx.beginPath()
      ctx.arc(lx + 6, y0 + 36, 6, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = '#6F6A63'
      ctx.fillText(label, lx + 18, y0 + 42)
      lx += ctx.measureText(label).width + 44
    })
  }

  return new Promise((resolve, reject) =>
    cvs.toBlob((b) => (b ? resolve(b) : reject(new Error('导出失败'))), 'image/png'),
  )
}

export interface CritiquePosterInput {
  critique: CritiqueResult
  placements?: Placement[]
  itemById?: (id: string) => Item | undefined
  title?: string
}

export async function renderCritiquePoster(input: CritiquePosterInput): Promise<Blob> {
  const W = POSTER_W
  const H = POSTER_H
  const cvs = document.createElement('canvas')
  cvs.width = W
  cvs.height = H
  const ctx = cvs.getContext('2d')
  if (!ctx) throw new Error('浏览器不支持 Canvas 导出')
  try {
    await document.fonts?.ready
  } catch {
    /* ignore */
  }

  const c = input.critique
  const serif = "'Cormorant Garamond','Noto Serif SC','Songti SC',serif"
  const sans = "'Inter','PingFang SC','Microsoft YaHei',sans-serif"
  const mono = "'JetBrains Mono','SF Mono',Consolas,monospace"

  // Warm editorial paper background
  const bg = ctx.createLinearGradient(0, 0, 0, H)
  bg.addColorStop(0, '#FAF8F3')
  bg.addColorStop(1, '#EFECE3')
  ctx.fillStyle = bg
  ctx.fillRect(0, 0, W, H)

  // Hairline outer gallery border
  ctx.strokeStyle = 'rgba(20,19,18,0.12)'
  ctx.lineWidth = 2
  ctx.strokeRect(34, 34, W - 68, H - 68)

  // Masthead
  ctx.fillStyle = '#141312'
  ctx.font = `600 22px ${sans}`
  drawTracked(ctx, 'FITFORGE · VISUAL CRITIC', 68, 92, 5)
  ctx.font = `500 18px ${mono}`
  ctx.fillStyle = '#6F6A63'
  ctx.textAlign = 'right'
  const d = new Date()
  const modeBadge = c.mode === 'vlm' ? 'VLM VERIFIED' : c.mode === 'demo_precomputed' ? 'DEMO ARCHETYPE' : 'GEOMETRY ENGINE'
  ctx.fillText(
    `${modeBadge} · ${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(d.getDate()).padStart(2, '0')}`,
    W - 68,
    92,
  )
  ctx.textAlign = 'left'

  // Stage container (top visual area)
  const stX = 68
  const stY = 124
  const stW = W - 136
  const stH = 660
  ctx.fillStyle = '#F3EFE6'
  ctx.fillRect(stX, stY, stW, stH)
  ctx.strokeStyle = 'rgba(20,19,18,0.08)'
  ctx.lineWidth = 1.5
  ctx.strokeRect(stX, stY, stW, stH)

  // Draw collage image OR flatlay placements
  const collageImg = c.collage_url ? await loadImage(c.collage_url) : null
  if (collageImg) {
    const scale = Math.min(stW / collageImg.naturalWidth, stH / collageImg.naturalHeight)
    const dw = collageImg.naturalWidth * scale
    const dh = collageImg.naturalHeight * scale
    ctx.drawImage(collageImg, stX + (stW - dw) / 2, stY + (stH - dh) / 2, dw, dh)
  } else if (input.placements?.length && input.itemById) {
    const sorted = [...input.placements].sort((a, b) => a.z - b.z)
    const imgs = await Promise.all(
      sorted.map(async (p) => {
        const it = input.itemById?.(p.item_id)
        return { p, it, img: it ? await loadImage(cutoutOf(it)) : null }
      }),
    )
    for (const { p, img } of imgs) {
      if (!img) continue
      const drawW = stW * 0.36 * p.scale
      const drawH = (img.naturalHeight / img.naturalWidth) * drawW
      ctx.save()
      ctx.translate(stX + p.x * stW, stY + p.y * stH)
      ctx.rotate((p.rotation * Math.PI) / 180)
      ctx.shadowColor = 'rgba(40,30,20,0.18)'
      ctx.shadowBlur = 24
      ctx.shadowOffsetY = 10
      ctx.drawImage(img, -drawW / 2, -drawH / 2, drawW, drawH)
      ctx.restore()
    }
  }

  // Draw C1-C5 fatal pins on top of stage
  c.fatal.slice(0, 3).forEach((f) => {
    const px = stX + (f.bbox[0] + f.bbox[2] / 2) * stW
    const py = stY + (f.bbox[1] + f.bbox[3] / 2) * stH
    ctx.save()
    ctx.fillStyle = 'rgba(179,38,30,0.92)'
    ctx.beginPath()
    ctx.arc(px, py, 24, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#FAF8F3'
    ctx.lineWidth = 3
    ctx.stroke()
    ctx.fillStyle = '#FFFFFF'
    ctx.font = `700 18px ${mono}`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(f.code, px, py + 1)
    ctx.restore()
  })

  // Tilted -8deg Editorial Grade Stamp (top-right of stage)
  ctx.save()
  ctx.translate(stX + stW - 96, stY + 98)
  ctx.rotate((-8 * Math.PI) / 180)
  const gCol = gradeColor(c.grade)
  ctx.strokeStyle = gCol
  ctx.fillStyle = 'rgba(250,248,243,0.94)'
  ctx.lineWidth = 4
  ctx.beginPath()
  ctx.roundRect(-64, -64, 128, 128, 16)
  ctx.fill()
  ctx.stroke()
  ctx.fillStyle = gCol
  ctx.font = `600 68px ${serif}`
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  ctx.fillText(c.grade, 0, -10)
  ctx.font = `600 22px ${mono}`
  ctx.fillText(`${c.overall} / 100`, 0, 42)
  ctx.restore()

  // Roast Headline
  ctx.textAlign = 'left'
  ctx.textBaseline = 'alphabetic'
  ctx.fillStyle = '#141312'
  ctx.font = `600 38px ${serif}`
  const headline = `“${roast(c, 26) || c.headline}”`
  ctx.fillText(truncate(ctx, headline, W - 136), 68, 846)

  // 5-Axis Bars (left column) + Before->After Box (right column)
  const barX = 68
  const barY = 890
  const barW = 540
  DIM_ORDER.forEach((k, idx) => {
    const dim = c.dims[k]
    const y = barY + idx * 46
    ctx.fillStyle = '#3A3734'
    ctx.font = `500 20px ${sans}`
    ctx.fillText(dim.label, barX, y)

    // track
    ctx.fillStyle = 'rgba(20,19,18,0.09)'
    ctx.fillRect(barX + 110, y - 14, barW - 180, 12)
    // fill
    ctx.fillStyle = dim.score >= 88 ? '#4D6B4F' : dim.score >= 78 ? '#5C3D2E' : '#9A4A32'
    ctx.fillRect(barX + 110, y - 14, ((barW - 180) * Math.min(100, Math.max(0, dim.score))) / 100, 12)

    ctx.fillStyle = '#141312'
    ctx.font = `600 20px ${mono}`
    ctx.textAlign = 'right'
    ctx.fillText(String(dim.score), barX + barW, y)
    ctx.textAlign = 'left'
  })

  // Before -> After panel on the right
  const boxX = 648
  const boxY = 874
  const boxW = W - 68 - boxX
  const boxH = 228
  ctx.fillStyle = '#FFFFFF'
  ctx.strokeStyle = 'rgba(20,19,18,0.12)'
  ctx.lineWidth = 1.5
  ctx.beginPath()
  ctx.roundRect(boxX, boxY, boxW, boxH, 16)
  ctx.fill()
  ctx.stroke()

  ctx.fillStyle = '#9B7748'
  ctx.font = `600 15px ${mono}`
  ctx.fillText('ONE-FIX UPGRADE', boxX + 22, boxY + 34)

  if (c.one_fix && c.after) {
    const delta = Math.max(0, c.after.overall - c.overall)
    ctx.fillStyle = '#141312'
    ctx.font = `600 44px ${serif}`
    ctx.fillText(`${c.overall} → ${c.after.overall}`, boxX + 22, boxY + 90)
    ctx.fillStyle = '#4D6B4F'
    ctx.font = `600 22px ${mono}`
    ctx.fillText(`+${delta} 分 · 升至 ${c.after.grade}`, boxX + 22, boxY + 124)

    ctx.fillStyle = '#3A3734'
    ctx.font = `400 18px ${sans}`
    const lines = wrapText(ctx, c.one_fix.instruction, boxW - 44, 3)
    lines.forEach((ln, i) => ctx.fillText(ln, boxX + 22, boxY + 158 + i * 24))
  } else {
    ctx.fillStyle = '#4D6B4F'
    ctx.font = `600 34px ${serif}`
    ctx.fillText('结构闭环 · 直接出门', boxX + 22, boxY + 92)
    ctx.fillStyle = '#6F6A63'
    ctx.font = `400 18px ${sans}`
    const note = c.wear_actions[0] || '色彩、露边与量感均已达标。'
    wrapText(ctx, note, boxW - 44, 3).forEach((ln, i) => ctx.fillText(ln, boxX + 22, boxY + 136 + i * 26))
  }

  // Color ratio strip
  const swatches = flattenColorRatio(c.color_ratio).map((x) => x.swatch)
  const stripY = 1138
  if (swatches.length) {
    const totalW = W - 136
    let cx = 68
    const sum = swatches.reduce((acc, s) => acc + (s.ratio ?? 0.2), 0) || 1
    swatches.forEach((s) => {
      const w = ((s.ratio ?? 0.2) / sum) * totalW
      ctx.fillStyle = s.hex
      ctx.fillRect(cx, stripY, Math.max(4, w - 4), 14)
      cx += w
    })
  }

  // Footer with real scannable QR code
  ctx.fillStyle = 'rgba(20,19,18,0.10)'
  ctx.fillRect(68, 1184, W - 136, 1.5)

  ctx.fillStyle = '#141312'
  ctx.font = `600 28px ${serif}`
  ctx.fillText(input.title || 'Fitforge 视觉验收报告', 68, 1244)
  ctx.fillStyle = '#6F6A63'
  ctx.font = `400 20px ${sans}`
  ctx.fillText('扫码查看完整 C1–C5 定位诊断，10 秒测出你的今日穿搭', 68, 1284)
  ctx.font = `400 17px ${mono}`
  ctx.fillStyle = '#9B7748'
  const shareUrl = c.critique_id ? shareUrlFor(c.critique_id) : `${location.origin}/m`
  ctx.fillText(truncate(ctx, shareUrl, 660), 68, 1326)

  try {
    const qrDataUrl = await QRCode.toDataURL(shareUrl, {
      width: 156,
      margin: 1,
      color: { dark: '#141312', light: '#FAF8F3' },
    })
    const qrImg = await loadImage(qrDataUrl)
    if (qrImg) {
      ctx.drawImage(qrImg, W - 68 - 156, 1210, 156, 156)
    }
  } catch {
    /* skip QR on unexpected failure */
  }

  return new Promise((resolve, reject) =>
    cvs.toBlob((b) => (b ? resolve(b) : reject(new Error('海报导出失败'))), 'image/png'),
  )
}

export async function downloadPoster(input: PosterInput, preferShare = false) {
  const blob = await renderPoster(input)
  await shareOrDownloadBlob(blob, 'fitforge-look', input.title, preferShare)
}

export async function downloadCritiquePoster(input: CritiquePosterInput, preferShare = false) {
  const blob = await renderCritiquePoster(input)
  await shareOrDownloadBlob(blob, 'fitforge-critic', input.title || 'Fitforge 视觉验收报告', preferShare)
}

async function shareOrDownloadBlob(blob: Blob, prefix: string, title: string, preferShare: boolean) {
  const stamp = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '')
  const name = `${prefix}-${stamp}.png`
  const file = new File([blob], name, { type: 'image/png' })
  const nav = navigator as Navigator & { canShare?: (d: ShareData) => boolean }
  if (preferShare && nav.canShare?.({ files: [file] })) {
    try {
      await nav.share({ files: [file], title })
      return
    } catch {
      /* fall through to download */
    }
  }
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 4000)
}

function drawTracked(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, tracking: number) {
  let cx = x
  for (const ch of text) {
    ctx.fillText(ch, cx, y)
    cx += ctx.measureText(ch).width + tracking
  }
}
function measureTracked(ctx: CanvasRenderingContext2D, text: string, tracking: number) {
  let w = 0
  for (const ch of text) w += ctx.measureText(ch).width + tracking
  return w - tracking
}
function truncate(ctx: CanvasRenderingContext2D, text: string, max: number) {
  if (ctx.measureText(text).width <= max) return text
  let t = text
  while (t.length > 1 && ctx.measureText(t + '…').width > max) t = t.slice(0, -1)
  return t + '…'
}
function wrapText(ctx: CanvasRenderingContext2D, text: string, maxW: number, maxLines: number): string[] {
  const lines: string[] = []
  let line = ''
  for (const ch of text) {
    if (ctx.measureText(line + ch).width > maxW) {
      lines.push(line)
      line = ch
      if (lines.length >= maxLines - 1) break
    } else {
      line += ch
    }
  }
  if (line) lines.push(truncate(ctx, line, maxW))
  return lines.slice(0, maxLines)
}
