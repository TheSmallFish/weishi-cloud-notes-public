export enum Role {
  Student = 'student',
  Teacher = 'teacher',
  Admin = 'admin'
}

export const ALL_ROLES: Role[] = [Role.Student, Role.Teacher, Role.Admin];

export function roleLabel(role: string): Resource {
  switch (role) {
    case Role.Student: return $r('app.string.role_student');
    case Role.Teacher: return $r('app.string.role_teacher');
    case Role.Admin: return $r('app.string.role_admin');
    default: return $r('app.string.no_role');
  }
}
