const REQUEST_TIMEOUT_MS = 8000
const FILE_TIMEOUT_MS = 45000
const BATCH_TIMEOUT_MS = 360_000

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

export function confirmBatch(path) {
  return fetchJson(path, 'POST', undefined, BATCH_TIMEOUT_MS)
}

export function uploadFile(path, file) {
  return fetchJson(path, 'POST', file, FILE_TIMEOUT_MS)
}

async function fetchResponse(path, method, body, timeout, headers) {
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
  if (response.ok) return response
  const payload = await response.json().catch(() => null)
  const detail = payload?.detail ?? {}
  throw new AccountRequestError(detail.code ?? 'REQUEST_FAILED', detail)
}

async function fetchJson(path, method, body, timeout, headers) {
  const response = await fetchResponse(path, method, body, timeout, headers)
  if (response.status === 204) return
  const payload = await response.json().catch(() => null)
  if (payload === null) throw new AccountRequestError('REQUEST_FAILED')
  return payload
}

export async function downloadFile(path, name) {
  const response = await fetchResponse(path, 'GET', undefined, FILE_TIMEOUT_MS)
  const objectUrl = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(objectUrl), FILE_TIMEOUT_MS)
}
