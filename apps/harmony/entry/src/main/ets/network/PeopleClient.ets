import { http } from '@kit.NetworkKit';
import { ApiResponse, requestApi } from './ApiClient';

const PEOPLE_PATH: string = '/api/admin/accounts';

export interface ManagedPerson {
  id: number;
  personnel_id: string;
  login_name: string;
  display_name: string;
  roles: string[];
  enabled: boolean;
  deleted_at?: string | null;
  must_change_password: boolean;
}

export interface PeoplePage {
  accounts: ManagedPerson[];
  next_after: number | null;
}

export interface PersonChanges {
  display_name: string;
  enabled: boolean;
  roles: string[];
  reason: string;
}

export interface NewPerson extends PersonChanges {
  login_name: string;
}

export interface TemporaryCredential {
  account: ManagedPerson;
  initial_password: string;
}

export interface PeopleChange {
  id: number;
  actor_login: string;
  action: string;
  before: ManagedPerson | null;
  after: ManagedPerson;
  reason: string;
  occurred_at: string;
}

interface ResetInput {
  reason: string;
}

export class PeopleClient {
  private address: string;
  private token: string;

  constructor(address: string, token: string) {
    this.address = address;
    this.token = token;
  }

  list(query: string, status: string, after: number, role: string, size: number): Promise<ApiResponse> {
    const filters: string[] = ['after=' + after, 'page_size=' + size];
    if (role) filters.push('role=' + role);
    if (query) filters.push('q=' + encodeURIComponent(query));
    if (status === 'deleted') filters.push('deleted=true');
    else if (status) filters.push('enabled=' + status);
    return this.request(PEOPLE_PATH + '?' + filters.join('&'), http.RequestMethod.GET);
  }

  create(body: NewPerson): Promise<ApiResponse> {
    return this.request(PEOPLE_PATH, http.RequestMethod.POST, JSON.stringify(body));
  }

  update(id: number, body: PersonChanges): Promise<ApiResponse> {
    return this.request(PEOPLE_PATH + '/' + id, http.RequestMethod.PUT, JSON.stringify(body));
  }

  reset(id: number, reason: string): Promise<ApiResponse> {
    const body: ResetInput = { reason: reason };
    return this.request(PEOPLE_PATH + '/' + id + '/reset-password', http.RequestMethod.POST, JSON.stringify(body));
  }

  changeDeletion(id: number, deleting: boolean, reason: string): Promise<ApiResponse> {
    const action = deleting ? '/delete' : '/restore';
    const body: ResetInput = { reason: reason };
    return this.request(PEOPLE_PATH + '/' + id + action, http.RequestMethod.POST, JSON.stringify(body));
  }

  history(id: number, before: number): Promise<ApiResponse> {
    const filter = before > 0 ? '?before=' + before : '';
    return this.request(PEOPLE_PATH + '/' + id + '/history' + filter, http.RequestMethod.GET);
  }

  private request(path: string, method: http.RequestMethod, body: string = ''): Promise<ApiResponse> {
    return requestApi(this.address, path, method, this.token, body);
  }
}
