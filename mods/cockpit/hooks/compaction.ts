import type { CockpitBlock, CockpitGauge, CockpitNote, CockpitSkill, CockpitWorker } from '../types'

export const COOLDOWN_MS = 5 * 60_000
export const MAX_NOTES_PER_CWD = 20

export const PRESERVE =
  'Preserve verbatim: the goal, current step, done, next and constraints as last given to cockpit_update; the list of running workers with their rows and providers, because their reports arrive after compaction; every open decision the user has not answered; file paths touched this session. Say who set each constraint: the person, or you. Limits you wrote into a brief for a worker bind that worker, not this session.'

/** Adds `skill` last; a skill loaded again moves to the end, so the list reads oldest first. */
export function pushSkill(all: CockpitSkill[], skill: CockpitSkill): CockpitSkill[] {
  return [...all.filter(s => s.name !== skill.name), skill]
}

const skillNames = (skills: CockpitSkill[]) => skills.map(s => s.name).join(', ')

/** Appended to whatever the person typed after /compact; names the skills in force so the summary keeps them. */
export function withPreserve(instructions: string | undefined, skills: CockpitSkill[] = [], rules = ''): string {
  const named =
    skills.length > 0
      ? `${PRESERVE} The skills loaded this session stay in force after compaction: ${skillNames(skills)}; say so in the summary.`
      : PRESERVE
  const keep = rules ? `${named} The project's standing rules, verbatim: ${rules}` : named

  return instructions ? `${instructions}\n\n${keep}` : keep
}

/** Compact only at a closed unit of work, past the threshold, and not twice within the cooldown. */
export function shouldCompact(i: { block: CockpitBlock; gauge: CockpitGauge; threshold: number; now: number }): boolean {
  const { block, gauge } = i
  const isCooling = gauge.lastCompactionAt !== undefined && i.now - gauge.lastCompactionAt < COOLDOWN_MS

  return block.phaseDone && gauge.used >= i.threshold && !isCooling
}

/** Adds `note` and keeps the newest 20 of its cwd; other cwds are untouched. */
export function pushNote(all: CockpitNote[], note: CockpitNote): CockpitNote[] {
  const mine = [...all.filter(n => n.cwd === note.cwd), note].slice(-MAX_NOTES_PER_CWD)

  return [...all.filter(n => n.cwd !== note.cwd), ...mine]
}

export function notesFor(all: CockpitNote[], cwd: string): CockpitNote[] {
  return all.filter(n => n.cwd === cwd)
}

const workerLine = (w: CockpitWorker) =>
  `- ${[w.id, w.provider ?? '-', w.branch ?? '-', `since ${w.since ?? '-'}`].join(' · ')}`

/** The note as `/cockpit note` prints it. `n` counts entries for this cwd, this one included. */
export function buildNote(i: {
  cwd: string
  trigger: string
  n: number
  at: string
  block: CockpitBlock
  gauge: CockpitGauge
  workers: CockpitWorker[]
  skills?: CockpitSkill[]
  rules?: string
}): CockpitNote {
  const { block, gauge } = i
  const text = [
    `## ${i.at} — before compaction (${i.n}) — trigger ${i.trigger}`,
    `goal: ${block.goal}  now: ${block.now}  done: ${block.done}  next: ${block.next}  constraints: ${block.constraints}`,
    ...(i.rules ? [`project rules: ${i.rules}`] : []),
    'workers:',
    ...i.workers.map(workerLine),
    `skills: ${skillNames(i.skills ?? []) || '-'}`,
    `context: ${gauge.used} tokens (${Math.round(gauge.percent)}%)`,
  ].join('\n')

  return { cwd: i.cwd, header: text.split('\n')[0] as string, text }
}

/** The first message after a compaction. Without any update it still names the cwd, the command and the workers. */
export function resumePrompt(cwd: string, block: CockpitBlock, workers: CockpitWorker[], skills: CockpitSkill[] = [], rules = ''): string {
  const parts = [`Resume on ${cwd}. Run /cockpit note for the full pre-compaction state and read the memory files.`]
  if (block.updatedAt > 0) {
    parts.push(`Goal: ${block.goal}. Now: ${block.now}. Next: ${block.next}. Constraints: ${block.constraints}.`)
    parts.push("Those lines are your own last cockpit_update, not the person's words; where the two differ, the person's words hold.")
  }
  if (rules) parts.push(`Standing rules from the settings: ${rules}. They hold over the constraints above.`)
  if (workers.length > 0) {
    const list = workers.map(w => `${w.id} · ${w.provider ?? '-'}`).join(', ')
    parts.push(`Workers still running: ${list}; expect their reports and merge through the board.`)
  }
  if (skills.length > 0) {
    const paths = skills.filter(s => s.path).map(s => `${s.name}: ${s.path}`)
    parts.push(`Skills still in force: ${skillNames(skills)}; follow them as before this compaction.`)
    if (paths.length > 0) parts.push(`A skill marked truncated: read its full text again (${paths.join('; ')}).`)
  }
  parts.push('Rules a SessionStart hook injected still apply.')
  parts.push('Keep your context lean. Call cockpit_update first.')

  return parts.join(' ')
}
