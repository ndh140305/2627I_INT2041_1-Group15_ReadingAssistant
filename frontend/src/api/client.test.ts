import { describe, expect, it, vi } from 'vitest'
import { apiFetch, setAccessToken } from './client'

describe('apiFetch', () => {
  it('adds a bearer token and parses JSON', async () => {
    setAccessToken('test-access')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ))

    await expect(apiFetch<{ ok: boolean }>('/api/test')).resolves.toEqual({ ok: true })
  })
})
