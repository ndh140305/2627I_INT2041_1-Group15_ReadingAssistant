import { describe, expect, it } from 'vitest'

import { BehaviorSignals, MAX_SCORE, describeSignals, thresholdForPopup } from './scoring'

/**
 * The popup gate must be reachable for a genuinely hard paragraph but must not
 * fire on a single weak signal. These values are the contract for C4/C5.
 */
describe('dwell tiers', () => {
  it('gives no points below the baseline', () => {
    expect(new BehaviorSignals(0, { dwellRatio: 0.9 }).score).toBe(0)
  })

  it('steps up with ratio', () => {
    expect(new BehaviorSignals(0, { dwellRatio: 1.0 }).score).toBe(1)
    expect(new BehaviorSignals(0, { dwellRatio: 1.5 }).score).toBe(2)
    expect(new BehaviorSignals(0, { dwellRatio: 2.5 }).score).toBe(3)
    expect(new BehaviorSignals(0, { dwellRatio: 3.5 }).score).toBe(4)
  })
})

describe('popup gate at the default threshold (4)', () => {
  it('an easy paragraph read slowly does not fire at threshold 4', () => {
    const signals = new BehaviorSignals(0.1, { dwellRatio: 2.5 })
    expect(signals.score).toBeLessThan(4)
    expect(thresholdForPopup(signals, 4)).toBe(false)
  })

  it('fires for a hard paragraph read slowly', () => {
    const signals = new BehaviorSignals(0.95, { dwellRatio: 2.5 })
    expect(signals.score).toBeGreaterThanOrEqual(4)
    expect(thresholdForPopup(signals, 4)).toBe(true)
  })

  it('a medium paragraph needs an extra struggle signal', () => {
    const dwellOnly = new BehaviorSignals(0.5, { dwellRatio: 1.5 })
    expect(thresholdForPopup(dwellOnly, 4)).toBe(false)

    const withReread = new BehaviorSignals(0.5, { dwellRatio: 1.5, repeatRead: 2 })
    expect(thresholdForPopup(withReread, 4)).toBe(true)
  })

  it('a medium paragraph with only a text selection stays quiet', () => {
    // Selection is a signal but not decisive on its own for a medium paragraph.
    const signals = new BehaviorSignals(0.5, { dwellRatio: 0.9, reselect: 1 })
    expect(thresholdForPopup(signals, 4)).toBe(false)
  })

  it('is unreachable at threshold 8 without most signals maxed out', () => {
    const mild = new BehaviorSignals(0.5, { dwellRatio: 3.5, repeatRead: 1 })
    expect(thresholdForPopup(mild, 8)).toBe(false)

    const extreme = new BehaviorSignals(1, {
      dwellRatio: 3.5,
      leftViewport: 2,
      tabHidden: 2,
      repeatRead: 2,
      reselect: 2,
      fontIncrease: 2,
      abandon: true,
    })
    expect(thresholdForPopup(extreme, 8)).toBe(true)
  })
})

describe('caps and bounds', () => {
  it('never exceeds MAX_SCORE', () => {
    const maxed = new BehaviorSignals(1, {
      dwellRatio: 4,
      leftViewport: 99,
      tabHidden: 99,
      repeatRead: 99,
      reselect: 99,
      fontIncrease: 99,
      abandon: true,
    })
    expect(maxed.score).toBe(MAX_SCORE)
  })

  it('clamps intrinsic score into 0..1', () => {
    expect(new BehaviorSignals(5, {}).score).toBe(2)
    expect(new BehaviorSignals(-5, {}).score).toBe(0)
  })

  it('reports a reason list for the overlay', () => {
    expect(describeSignals({ dwellRatio: 2.6, repeatRead: 1, reselect: 1 })).toContain('reread')
    expect(describeSignals({})).toBe('')
  })
})
