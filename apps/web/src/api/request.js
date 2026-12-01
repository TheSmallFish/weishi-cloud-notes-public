const REQUEST_TIMEOUT_MS = 8000
const FILE_TIMEOUT_MS = 45000

export class AccountRequestError extends Error {
  constructor(code, detail = {}) {
    super(code)
    this.code = code
    this.detail = detail
  }
}

export function request(path, method = 'GET', body) {
  return fetchJson(path, method, body === undefined ? undefined : JSON.stringify(body), REQUEST_TIMEOUT_MS,
    body === undefined ? undefined : { 'Content-Type': 'application/json' })
}

export function uploadFile(path, file) {
  return fetchJson(path, 'POST', file, FILE_TIMEOUT_MS)
}

async function fetchJson(path, method, body, timeout, headers) {
  let response
  try {
    response = await fetch(path, {
      method,
      body,
      headers,
      credentials: 'same-origin',
      cache: 'no-store',
      signal: AbortSignal.timeout(timeout),
    })
  } catch {
    throw new AccountRequestError('NETWORK_UNAVAILABLE')
  }
  if (response.status === 204) return
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail ?? {}
    throw new AccountRequestError(detail.code ?? 'REQUEST_FAILED', detail)
  }
  if (payload === null) throw new AccountRequestError('REQUEST_FAILED')
  return payload
}
