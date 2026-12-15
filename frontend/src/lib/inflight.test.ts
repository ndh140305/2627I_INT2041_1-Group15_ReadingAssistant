import { describe, expect, it, vi } from 'vitest'

import { once } from './inflight'

describe('once', () => {
  it('shares a pending request between callers with the same key', async () => {
    let resolve: (value: string) => void = () => {}
    const request = vi.fn(() => new Promise<string>((r) => (resolve = r)))
    const first = once('quiz:s:p:1', request)
    const second = once('quiz:s:p:1', request)
    resolve('quiz-1')
    expect(await first).toBe('quiz-1')
    expect(await second).toBe('quiz-1')
    expect(request).toHaveBeenCalledTimes(1)
  })

  it('sends again once the previous request has settled', async () => {
    const request = vi.fn(async () => 'ok')
    await once('k', request)
    await once('k', request)
    expect(request).toHaveBeenCalledTimes(2)
  })

  it('does not share between different keys and forgets failures', async () => {
    const failing = vi.fn(async () => {
      throw new Error('boom')
    })
    await expect(once('a', failing)).rejects.toThrow('boom')
    await expect(once('a', failing)).rejects.toThrow('boom')
    expect(failing).toHaveBeenCalledTimes(2)
    const other = vi.fn(async () => 'b')
    expect(await once('b', other)).toBe('b')
  })
})
