import { http } from '@kit.NetworkKit';
import { normalizeApiOrigin } from '../config/RuntimeConfig';

const REQUEST_TIMEOUT_MS: number = 8000;

interface ErrorDetail {
  code: string;
  min_length?: number;
}

interface ErrorBody {
  detail?: ErrorDetail;
}

export class ApiResponse {
  data: string = '';
  error: string = '';
  minLength: number = 0;
}

export async function requestApi(address: string, path: string, method: http.RequestMethod,
  token: string = '', payload: string = ''): Promise<ApiResponse> {
  const result = new ApiResponse();
  const origin = normalizeApiOrigin(address);
  if (origin === undefined) {
    result.error = 'INVALID_ADDRESS';
    return result;
  }
  const request = http.createHttp();
  try {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = 'Bearer ' + token;
    const options: http.HttpRequestOptions = {
      method: method, header: headers, expectDataType: http.HttpDataType.STRING,
      connectTimeout: REQUEST_TIMEOUT_MS, readTimeout: REQUEST_TIMEOUT_MS, usingCache: false
    };
    if (payload) options.extraData = payload;
    const response = await request.request(origin + path, options);
    if (response.responseCode === http.ResponseCode.NO_CONTENT) return result;
    if (typeof response.result !== 'string') {
      result.error = 'REQUEST_FAILED';
    } else if (response.responseCode === http.ResponseCode.OK || response.responseCode === http.ResponseCode.CREATED) {
      JSON.parse(response.result);
      result.data = response.result;
    } else {
      const body = JSON.parse(response.result) as ErrorBody;
      result.error = body.detail?.code ?? 'REQUEST_FAILED';
      result.minLength = body.detail?.min_length ?? 0;
    }
  } catch {
    result.error = 'NETWORK_UNAVAILABLE';
  } finally {
    request.destroy();
  }
  return result;
}
