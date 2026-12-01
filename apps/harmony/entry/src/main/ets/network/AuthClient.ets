import { http } from '@kit.NetworkKit';
import { requestApi } from './ApiClient';

const AUTH_PATH: string = '/api/auth';

export interface AccountView {
  personnel_id: string;
  login_name?: string;
  display_name: string;
  phone_number?: string;
  roles: string[];
  must_change_password: boolean;
}

interface ResponseBody {
  account?: AccountView;
  token?: string;
}

interface LoginInput {
  login_name: string;
  password: string;
  transport: string;
}

interface PhoneInput {
  phone_number: string;
}

interface PasswordInput {
  current_password: string | null;
  new_password: string;
}

export class AuthResult {
  account: AccountView | null = null;
  token: string = '';
  error: string = '';
  minLength: number = 0;
}

async function request(address: string, path: string, method: http.RequestMethod,
  token: string = '', payload: string = ''): Promise<AuthResult> {
  const result = new AuthResult();
  const response = await requestApi(address, AUTH_PATH + path, method, token, payload);
  result.error = response.error;
  result.minLength = response.minLength;
  if (!response.data) return result;
  const body = JSON.parse(response.data) as ResponseBody;
  if (body.account === undefined || body.token === undefined) {
    result.error = 'REQUEST_FAILED';
  } else {
    result.account = body.account;
    result.token = body.token;
  }
  return result;
}

export function signIn(address: string, loginName: string, password: string): Promise<AuthResult> {
  const payload: LoginInput = { login_name: loginName, password: password, transport: 'native' };
  return request(address, '/login', http.RequestMethod.POST, '', JSON.stringify(payload));
}

export function changePassword(address: string, token: string, current: string, next: string): Promise<AuthResult> {
  const payload: PasswordInput = { current_password: current || null, new_password: next };
  return request(address, '/password', http.RequestMethod.POST, token, JSON.stringify(payload));
}

export async function savePhone(address: string, token: string, number: string): Promise<AuthResult> {
  const body: PhoneInput = { phone_number: number };
  const response = await requestApi(address, AUTH_PATH + '/profile', http.RequestMethod.PUT, token, JSON.stringify(body));
  const result = new AuthResult();
  result.error = response.error;
  if (response.data) result.account = JSON.parse(response.data) as AccountView;
  return result;
}

export function signOut(address: string, token: string): Promise<AuthResult> {
  return request(address, '/logout', http.RequestMethod.POST, token);
}
