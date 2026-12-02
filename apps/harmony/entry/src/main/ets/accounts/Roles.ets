export enum Role {
  Student = 'student',
  Teacher = 'teacher',
  Admin = 'admin'
}

export function roleLabel(role: string): Resource {
  switch (role) {
    case Role.Student: return $r('app.string.role_student');
    case Role.Teacher: return $r('app.string.role_teacher');
    case Role.Admin: return $r('app.string.role_admin');
    default: return $r('app.string.no_role');
  }
}
