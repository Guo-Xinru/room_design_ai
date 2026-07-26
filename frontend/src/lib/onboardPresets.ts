/**
 * Onboard preset values and the query builder.
 *
 * Every value here is grounded in the real indexed IKEA catalog (2943 items in
 * ChromaDB) — see the data audit that produced them. Do not add options that
 * aren't backed by that data (e.g. there is no Lighting/Dining category, and
 * Wardrobe was dropped because <$100 has only 3 items).
 *
 * The design intent: a required furniture CATEGORY anchors retrieval (the noun
 * the query is built around), while colour / style / budget are optional
 * modifiers layered on top. This keeps the generated query focused — the kind
 * of input local models handle well — instead of a bare style phrase, which
 * lfm2.5 tends to answer with an emit fallback.
 */

export interface CategoryPreset {
  /** Card label shown to the user. */
  label: string
  /** Noun spliced into the query — may differ from the label (Storage -> "chest of drawers"). */
  noun: string
}

// Required, single-select. 8 amply-stocked categories (each ≥111 items).
export const CATEGORIES: CategoryPreset[] = [
  { label: 'Bookshelf', noun: 'bookshelf' },
  { label: 'Chair', noun: 'chair' },
  { label: 'Table', noun: 'table' },
  { label: 'Sofa', noun: 'sofa' },
  { label: 'Bed', noun: 'bed' },
  { label: 'Cabinet', noun: 'cabinet' },
  { label: 'Outdoor', noun: 'outdoor furniture' },
  { label: 'Storage', noun: 'chest of drawers' },
]

// Optional colour, single-select. Top colour tokens by frequency in the indexed
// text; lowercased into the query so they match the embedded descriptor words.
export const COLOURS = ['white', 'black', 'brown', 'grey', 'beige', 'blue', 'red', 'green'] as const

// Optional style, single-select. Pure query adjectives — the catalog has no
// style field, so these only nudge semantic similarity, nothing more.
export const STYLES = ['Scandinavian', 'Modern', 'Industrial', 'Japandi'] as const

export interface BudgetTier {
  label: string
  value: number
}

// Optional budget. Ceilings chosen so no category empties out: $100 is omitted
// because Sofa/Bed/Cabinet have too few items under it; from $300 up every
// category has stock.
export const BUDGET_TIERS: BudgetTier[] = [
  { label: 'Under $300', value: 300 },
  { label: 'Under $800', value: 800 },
]

export interface OnboardSelection {
  /** Query noun of the chosen category, or null when none / custom. */
  categoryNoun: string | null
  colour: string | null
  style: string | null
  /** Price ceiling in USD, or null for no budget filter. */
  budget: number | null
  custom: boolean
  customText: string
}

/**
 * Assemble the focused query sent to /chat.
 *   A {colour?} {style?} {category} [under {budget?}]
 * Budget rides as natural language ("under 300") for the agent's
 * search_furniture to parse into max_price — no structured price channel is
 * added. Custom input is passed through verbatim (no template wrapping), which
 * is the honest "experimental" path: a bare free-text vision can still trip the
 * model's emit fallback.
 */
export function buildQuery(sel: OnboardSelection): string {
  if (sel.custom) return sel.customText.trim()
  if (!sel.categoryNoun) return ''

  // Plain "A" article by intent — retrieval matches on tokens, so a/an grammar
  // isn't worth special-casing.
  const words = ['A']
  if (sel.colour) words.push(sel.colour)
  if (sel.style) words.push(sel.style.toLowerCase())
  words.push(sel.categoryNoun)

  let query = words.join(' ')
  if (sel.budget != null) query += ` under ${sel.budget}`
  return query
}
