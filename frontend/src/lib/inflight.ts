/**
 * Share one in-flight request between callers that ask for the same thing.
 *
 * Panels create server state when they open (a suggestion, a quiz round). React
 * StrictMode runs their effect twice in development, and a double click does the
 * same in production; the second POST then failed with 409 "Vòng này đã tồn tại"
 * or raced the first one into a unique-key error. While a request for `key` is
 * pending, later calls get the same promise instead of sending another request.
 */
const pending = new Map<string, Promise<unknown>>()

export function once<T>(key: string, request: () => Promise<T>): Promise<T> {
  const existing = pending.get(key)
  if (existing) return existing as Promise<T>
  const promise = request().finally(() => {
    pending.delete(key)
  })
  pending.set(key, promise)
  return promise
}
