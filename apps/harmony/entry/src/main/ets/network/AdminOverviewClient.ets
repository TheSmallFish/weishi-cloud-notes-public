import { http } from '@kit.NetworkKit';
import { ApiResponse, requestApi } from './ApiClient';

interface RoleTotals {
  student: number;
  teacher: number;
  admin: number;
}

export interface AdminOverview {
  roles: RoleTotals;
  pending_imports: number;
  latest_pending_import_id: number | null;
}

export function readAdminOverview(address: string, token: string): Promise<ApiResponse> {
  return requestApi(address, '/api/labs/dashboard/admin', http.RequestMethod.GET, token);
}
