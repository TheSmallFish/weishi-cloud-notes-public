import { url } from '@kit.ArkTS';
import { http } from '@kit.NetworkKit';

const HEALTH_PATH: string = '/api/health';
const REQUEST_TIMEOUT_MS: number = 5000;

export enum ConnectionResult {
  Connected,
  InvalidAddress,
  UnexpectedResponse,
  Unreachable
}

interface HealthPayload {
  status?: string;
}

function parseHealthUrl(address: string): string | undefined {
  try {
    const parsed = url.URL.parseURL(address.trim());
    const usesHttp = parsed.protocol === 'http:' || parsed.protocol === 'https:';
    if (!usesHttp || !parsed.hostname || parsed.username || parsed.password ||
      parsed.pathname !== '/' || parsed.search || parsed.hash) {
      return undefined;
    }
    return parsed.origin + HEALTH_PATH;
  } catch {
    return undefined;
  }
}

export async function checkApiHealth(address: string): Promise<ConnectionResult> {
  const healthUrl = parseHealthUrl(address);
  if (healthUrl === undefined) {
    return ConnectionResult.InvalidAddress;
  }

  const client = http.createHttp();
  try {
    const options: http.HttpRequestOptions = {
      method: http.RequestMethod.GET,
      expectDataType: http.HttpDataType.STRING,
      connectTimeout: REQUEST_TIMEOUT_MS,
      readTimeout: REQUEST_TIMEOUT_MS,
      usingCache: false
    };
    const response = await client.request(healthUrl, options);
    const body = response.result;
    if (response.responseCode !== http.ResponseCode.OK || typeof body !== 'string') {
      return ConnectionResult.UnexpectedResponse;
    }
    try {
      const payload = JSON.parse(body) as HealthPayload;
      return payload?.status === 'ok' ? ConnectionResult.Connected : ConnectionResult.UnexpectedResponse;
    } catch {
      return ConnectionResult.UnexpectedResponse;
    }
  } catch {
    return ConnectionResult.Unreachable;
  } finally {
    client.destroy();
  }
}
