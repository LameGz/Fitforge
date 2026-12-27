import type { Item, Placement } from '@/types'
import { roleOf } from './catalog'

/** Mirror of rule_engine.SLOT — used for instant client-side placement. */
export const SLOT: Record<string, Omit<Placement, 'item_id' | 'role'>> = {
  outerwear: { x: 0.29, y: 0.28, scale: 1.05, rotation: -2, z: 400 },
  mid_layer: { x: 0.65, y: 0.27, scale: 0.88, rotation: 3, z: 350 },
  top: { x: 0.5, y: 0.25, scale: 0.92, rotation: 0, z: 300 },
  one_piece: { x: 0.44, y: 0.45, scale: 1.15, rotation: 0, z: 300 },
  bottom: { x: 0.48, y: 0.65, scale: 1.08, rotation: 0, z: 100 },
  shoes: { x: 0.77, y: 0.81, scale: 0.58, rotation: 10, z: 200 },
  bag: { x: 0.2, y: 0.68, scale: 0.56, rotation: -6, z: 500 },
  accessory: { x: 0.79, y: 0.22, scale: 0.44, rotation: 8, z: 600 },
}

/** Client-side flat-lay placement for an id list (same logic as the studio canvas). */
export function autoPlace(ids: string[], resolve: (id: string) => Item | undefined): Placement[] {
  const out: Placement[] = []
  const seen: Record<string, number> = {}
  ids.forEach((id) => {
    const item = resolve(id)
    if (!item) return
    const role = roleOf(item)
    const slot = SLOT[role] ?? SLOT.top
    const dupes = seen[role] ?? 0
    seen[role] = dupes + 1
    out.push({
      item_id: id,
      role,
      x: Math.min(0.92, slot.x + dupes * 0.07),
      y: Math.min(0.92, slot.y + dupes * 0.05),
      scale: slot.scale,
      rotation: slot.rotation,
      z: slot.z + dupes,
    })
  })
  return out
}
