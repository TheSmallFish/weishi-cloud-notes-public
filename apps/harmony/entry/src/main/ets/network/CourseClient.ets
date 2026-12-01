import { http } from '@kit.NetworkKit';
import { ApiResponse, requestApi } from './ApiClient';

const COURSE_API: string = '/api/courses';

export enum JoinMode {
  Open = 'open',
  Code = 'code',
  Closed = 'closed'
}

export interface Course {
  id: number;
  name: string;
  term: string;
  description: string;
  teacher_name: string;
  join_mode: JoinMode;
  join_code?: string;
  archived: boolean;
  historical: boolean;
  member_count?: number;
  can_delete?: boolean;
}

export interface CourseWorkspace {
  mine: Course[];
  available: Course[];
}

export interface CourseConflict {
  course_name: string;
  course_starts_at: string;
  enrolled_starts_at: string;
}

export interface CourseJoinPreview {
  course: Course;
  scheduled_count: number;
  conflict_count: number;
  conflicts: CourseConflict[];
  conflict_key?: string;
}

function conflictQuery(key: string): string {
  return key ? '?conflict_key=' + encodeURIComponent(key) : '';
}

export interface CourseDraft {
  name: string;
  term: string;
  description: string;
  join_mode: JoinMode;
  request_key: string;
}

interface CourseCode {
  code: string;
}

export class CourseClient {
  private address: string;
  private token: string;

  constructor(address: string, token: string) {
    this.address = address;
    this.token = token;
  }

  list(role: string, query: string): Promise<ApiResponse> {
    return requestApi(this.address, COURSE_API + '?role=' + encodeURIComponent(role) + '&q=' + encodeURIComponent(query),
      http.RequestMethod.GET, this.token);
  }

  create(draft: CourseDraft): Promise<ApiResponse> {
    return requestApi(this.address, COURSE_API, http.RequestMethod.POST, this.token, JSON.stringify(draft));
  }

  remove(id: number): Promise<ApiResponse> {
    return requestApi(this.address, '/api/labs/courses/' + id, http.RequestMethod.DELETE, this.token);
  }

  preview(id: number): Promise<ApiResponse> {
    return requestApi(this.address, COURSE_API + '/' + id + '/join/preview', http.RequestMethod.POST, this.token);
  }

  previewByCode(code: string): Promise<ApiResponse> {
    const body: CourseCode = { code: code };
    return requestApi(this.address, COURSE_API + '/join-code/preview', http.RequestMethod.POST, this.token, JSON.stringify(body));
  }

  join(id: number, key: string = ''): Promise<ApiResponse> {
    return requestApi(this.address, COURSE_API + '/' + id + '/join' + conflictQuery(key), http.RequestMethod.POST, this.token);
  }

  joinByCode(code: string, key: string = ''): Promise<ApiResponse> {
    const body: CourseCode = { code: code };
    return requestApi(this.address, COURSE_API + '/join-code' + conflictQuery(key), http.RequestMethod.POST,
      this.token, JSON.stringify(body));
  }
}
