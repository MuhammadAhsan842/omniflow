/**
 * Helpers to render GET /api/v1/agents/roadmap on the UI (no static demo cards).
 */

export type RoadmapItem = { id?: string; name?: string; status?: string; notes?: string }
export type RoadmapCategory = { id?: string; title?: string; items?: RoadmapItem[] }

export function parseRoadmapCategories(raw: unknown): RoadmapCategory[] {
  if (!raw || typeof raw !== 'object') return []
  const c = (raw as { categories?: unknown }).categories
  return Array.isArray(c) ? (c as RoadmapCategory[]) : []
}

export function categoryImplementationStats(cat: RoadmapCategory): {
  implemented: number
  partial: number
  planned: number
  total: number
  pctImplemented: number
} {
  const items = Array.isArray(cat.items) ? cat.items : []
  let implemented = 0
  let partial = 0
  let planned = 0
  for (const it of items) {
    const st = (it.status || 'planned').toLowerCase()
    if (st === 'implemented') implemented += 1
    else if (st === 'partial') partial += 1
    else planned += 1
  }
  const total = items.length || 1
  const pctImplemented = Math.round((implemented / total) * 100)
  return { implemented, partial, planned, total: items.length, pctImplemented }
}

const CARD_COLORS = ['var(--talent-c)', 'var(--finance-c)', 'var(--growth-c)', 'var(--market-c)', 'var(--insight-c)', 'var(--teal)'] as const

export function roadmapCategoryToAgentCard(
  cat: RoadmapCategory,
  index: number,
): {
  name: string
  desc: string
  tasksLabel: string
  accLabel: string
  color: string
  processing: boolean
} {
  const title = (cat.title || cat.id || 'Capability area').trim()
  const items = Array.isArray(cat.items) ? cat.items : []
  const first = items[0]
  const desc = (first?.name || 'See roadmap for capabilities in this area.').slice(0, 220)
  const st = categoryImplementationStats(cat)
  const processing = st.partial > st.implemented && st.partial > 0
  return {
    name: title.length > 42 ? `${title.slice(0, 40)}…` : title,
    desc,
    tasksLabel: `${st.total} capabilities tracked`,
    accLabel: `${st.pctImplemented}% shipped`,
    color: CARD_COLORS[index % CARD_COLORS.length],
    processing,
  }
}
