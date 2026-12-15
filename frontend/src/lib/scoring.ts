/**
 * Popup-timing model (client-side, decision D-33).
 *
 * Score range is 0..11 while the user threshold is 3..8, so:
 * - a single weak signal never fires a popup;
 * - an intrinsically hard paragraph read slowly does fire;
 * - a "medium" paragraph needs an extra struggle signal (re-read, selection,
 *   tab switch) before it crosses the default threshold 4.
 *
 * Weights mirror docs/CONTRACTS/difficulty.md §C4 and are covered by
 * `scoring.test.ts`.
 */

export type SignalSnapshotEntry = {
  score: number
  dwellRatio: number
  reason: string
}

export type SignalSnapshot = Record<string, SignalSnapshotEntry>

export type BehaviorOptions = {
  dwellRatio?: number
  leftViewport?: number
  tabHidden?: number
  reselect?: number
  repeatRead?: number
  fontIncrease?: number
  abandon?: boolean
}

/**
 * Dwell bucketed: reading 2x longer than expected matters more than 1.1x.
 * Max dwell contribution is 4 points.
 */
export const DWELL_TIERS: ReadonlyArray<{ min: number; points: number }> = [
  { min: 3.5, points: 4 },
  { min: 2.5, points: 3 },
  { min: 1.5, points: 2 },
  { min: 1.0, points: 1 },
]

/**
 * Highest score reachable with every signal maxed out:
 * dwell 4 + viewport 2 + tab 1.5 + reselect 2 + reread 1.5 + font 1 + abandon 1 + prior 2.
 */
export const MAX_SCORE = 15

function clamp01(value: number): number {
  return Math.max(0, Math.min(1, value))
}

export class BehaviorSignals {
  intrinsicScore: number | null
  dwellRatio: number
  leftViewport: number
  tabHidden: number
  reselect: number
  repeatRead: number
  fontIncrease: number
  abandon: boolean

  constructor(intrinsicScore: number | null, options: BehaviorOptions = {}) {
    this.intrinsicScore = intrinsicScore
    this.dwellRatio = options.dwellRatio ?? 0
    this.leftViewport = options.leftViewport ?? 0
    this.tabHidden = options.tabHidden ?? 0
    this.reselect = options.reselect ?? 0
    this.repeatRead = options.repeatRead ?? 0
    this.fontIncrease = options.fontIncrease ?? 0
    this.abandon = options.abandon ?? false
  }

  computeScore(): number {
    let score = 0
    for (const tier of DWELL_TIERS) {
      if (this.dwellRatio >= tier.min) {
        score += tier.points
        break
      }
    }
    score += Math.min(2, this.leftViewport)
    score += Math.min(1.5, 0.75 * this.tabHidden)
    // Highlighting text is a strong struggle signal: the reader is re-encoding.
    score += Math.min(2, 1 * this.reselect)
    score += Math.min(1.5, 0.75 * this.repeatRead)
    score += Math.min(1, 0.5 * this.fontIncrease)
    if (this.abandon) score += 1
    if (this.intrinsicScore != null) {
      score += 2 * clamp01(this.intrinsicScore)
    }
    return Math.round(score * 100) / 100
  }

  get score(): number {
    return this.computeScore()
  }
}

export function thresholdForPopup(signals: BehaviorSignals, threshold: number): boolean {
  return signals.computeScore() >= threshold
}

/** Human-readable signal list for the debug overlay. */
export function describeSignals(options: BehaviorOptions): string {
  const parts: string[] = []
  const ratio = options.dwellRatio ?? 0
  for (const tier of DWELL_TIERS) {
    if (ratio >= tier.min) {
      parts.push(`dwell×${tier.min}`)
      break
    }
  }
  if (options.tabHidden) parts.push(`tab×${options.tabHidden}`)
  if (options.reselect) parts.push(`select×${options.reselect}`)
  if (options.repeatRead) parts.push(`reread×${options.repeatRead}`)
  if (options.fontIncrease) parts.push(`font×${options.fontIncrease}`)
  if (options.abandon) parts.push('abandon')
  return parts.join(' ')
}
