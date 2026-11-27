const HEALTH_PATH = '/api/health'
const REQUEST_TIMEOUT_MS = 5000

export async function checkApiHealth() {
  const response = await fetch(HEALTH_PATH, {
    cache: 'no-store',
    signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
  })
  if (!response.ok) {
    return false
  }

  const payload = await response.json()
  return payload?.status === 'ok'
}
