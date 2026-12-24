/** What a person or a project may set; names as in the manifest's `userConfig`. */
export type CockpitOptions = {
  /** Compact at a task boundary from this many tokens. */
  thresholdTokens: number
  /** Standing rules, repeated after every compaction; no cockpit_update changes them. */
  constraints: string
  /** Whether a subagent's cockpit_update may write the main session's block. */
  helpersMayUpdate: boolean
}

export const DEFAULTS: CockpitOptions = { thresholdTokens: 200_000, constraints: '', helpersMayUpdate: false }

/** Weakest first. The engine reads `pluginConfigs` from the person's settings only, so the mod reads these itself. */
export const PROJECT_FILES = ['.claude/settings.json', '.claude/settings.local.json']

// the rules go into the first message after a compaction: a paragraph, not a document
const MAX_CONSTRAINTS = 600

/** `base` with every value of the right type in `raw` laid over it; anything else is left out. */
export function withOptions(base: CockpitOptions, raw: unknown): CockpitOptions {
  if (typeof raw !== 'object' || raw === null) return base
  const o = raw as Record<string, unknown>
  const out = { ...base }
  if (typeof o.thresholdTokens === 'number' && o.thresholdTokens > 0) out.thresholdTokens = o.thresholdTokens
  if (typeof o.constraints === 'string') out.constraints = o.constraints.replace(/\s+/g, ' ').trim().slice(0, MAX_CONSTRAINTS)
  if (typeof o.helpersMayUpdate === 'boolean') out.helpersMayUpdate = o.helpersMayUpdate

  return out
}

/** The cockpit's options in the text of a settings file; undefined when there are none. Throws on broken JSON. */
export function optionsIn(settings: string): unknown {
  return (JSON.parse(settings) as { pluginConfigs?: { cockpit?: { options?: unknown } } } | null)?.pluginConfigs?.cockpit?.options
}
