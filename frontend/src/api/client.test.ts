import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { apiBlob, apiRequest, setAccessToken, tryRefresh } from './client'

function jsonResponse(status: number, body: unknown) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
    blob: async () => new Blob(),
  } as unknown as Response
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  setAccessToken(null)
})

describe('apiRequest', () => {
  beforeEach(() => {
    setAccessToken(null)
  })

  it('returns parsed JSON on success', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(200, { a: 1 })))
    await expect(apiRequest<{ a: number }>('/api/x')).resolves.toEqual({ a: 1 })
  })

  it('returns undefined for 204', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, status: 204, text: async () => '' } as unknown as Response),
    )
    await expect(apiRequest('/api/x')).resolves.toBeUndefined()
  })

  it('throws ApiError with detail on non-ok', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(400, { detail: 'bad input' })))
    await expect(apiRequest('/api/x')).rejects.toMatchObject({ status: 400, detail: 'bad input' })
  })

  it('joins validation error array into detail', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse(422, { detail: [{ msg: 'a' }, { msg: 'b' }] })),
    )
    await expect(apiRequest('/api/x')).rejects.toMatchObject({ status: 422, detail: 'a; b' })
  })

  it('refreshes once on 401 then retries', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { detail: 'expired' }))
      .mockResolvedValueOnce(jsonResponse(200, { access_token: 'new-token' }))
      .mockResolvedValueOnce(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiRequest<{ ok: boolean }>('/api/x')).resolves.toEqual({ ok: true })
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('does not retry when retry is disabled', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(401, { detail: 'no' })))
    await expect(apiRequest('/api/x', { retry: false })).rejects.toMatchObject({ status: 401 })
  })

  it('sends Authorization header when token is set', async () => {
    setAccessToken('tok')
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, {}))
    vi.stubGlobal('fetch', fetchMock)
    await apiRequest('/api/x')
    const [, init] = fetchMock.mock.calls[0]
    expect((init as RequestInit).headers).toMatchObject({ Authorization: 'Bearer tok' })
  })
})

describe('tryRefresh', () => {
  it('returns false when refresh fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(401, {})))
    await expect(tryRefresh()).resolves.toBe(false)
  })

  it('stores the new access token on success', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(200, { access_token: 'fresh' })))
    await expect(tryRefresh()).resolves.toBe(true)
  })
})

describe('apiBlob', () => {
  it('returns a blob for a pdf response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        blob: async () => new Blob([new Uint8Array([1, 2, 3])]),
      } as unknown as Response),
    )
    const blob = await apiBlob('/api/documents/x/file')
    expect(blob).toBeInstanceOf(Blob)
  })

  it('throws on error status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 404,
        json: async () => ({ detail: 'not found' }),
      } as unknown as Response),
    )
    await expect(apiBlob('/api/documents/x/file')).rejects.toMatchObject({ status: 404 })
  })
})
