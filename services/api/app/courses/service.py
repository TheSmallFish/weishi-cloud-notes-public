import secrets

from fastapi import HTTPException, status
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..accounts.models import Account, Role
from ..settings import COURSE_PAGE_SIZE
from ..accounts.service import utc_now
from ..labs.events import set_membership
from .models import JOIN_CODE_LIMIT, Course, CourseMember, JoinMode
from .retention import course_has_activity, course_has_activity_expr
from .schedule import join_schedule
from .schemas import CodeInput, CoursePage, CourseView, CourseWorkspace, JoinPreview, NewCourse


def generate_join_code() -> str:
    return secrets.token_hex(JOIN_CODE_LIMIT // 2).upper()


def course_view(course: Course, teacher_name: str, *, joined: bool = False, member_count: int | None = None,
                historical: bool = False, can_delete: bool = False) -> CourseView:
    return CourseView(
        id=course.id, name=course.name, term=course.term, description=course.description,
        teacher_name=teacher_name, join_mode=JoinMode(course.join_mode),
        join_code=course.join_code if member_count is not None else None, joined=joined, member_count=member_count,
        archived=course.archived_at is not None, historical=historical, can_delete=can_delete,
    )


def member_count(database: Session, course_id: int) -> int:
    return database.scalar(select(func.count()).select_from(CourseMember).where(CourseMember.course_id == course_id, CourseMember.left_at.is_(None)))


def teacher_rows(teacher: Account):
    members = (select(func.count()).select_from(CourseMember)
               .where(CourseMember.course_id == Course.id, CourseMember.left_at.is_(None))
               .correlate(Course).scalar_subquery())
    return select(Course, members, course_has_activity_expr(Course.id)).where(Course.teacher_id == teacher.id)


def teaching_views(rows, teacher):
    return [course_view(course, teacher.display_name, member_count=count,
                        can_delete=course.archived_at is None and not has_activity)
            for course, count, has_activity in rows]


def teacher_workspace(database: Session, teacher: Account) -> CourseWorkspace:
    rows = database.execute(teacher_rows(teacher).order_by(Course.id.desc()))
    return CourseWorkspace(mine=teaching_views(rows, teacher), available=[])


def student_rows(student: Account):
    return (select(Course, Account.display_name, CourseMember.account_id, CourseMember.left_at)
            .join(Account, Account.id == Course.teacher_id)
            .outerjoin(CourseMember, and_(CourseMember.course_id == Course.id, CourseMember.account_id == student.id)))


def student_workspace(
    database: Session, student: Account, q: str, *, include_available: bool = True,
) -> CourseWorkspace:
    visible = CourseMember.account_id.is_not(None)
    if include_available:
        visible = or_(visible, and_(Course.join_mode == JoinMode.OPEN, Course.archived_at.is_(None)))
    results = database.execute(student_rows(student).where(visible).order_by(Course.id.desc()))
    mine = []
    available = []
    query = q.casefold()
    for course, teacher, member, left_at in results:
        if member is not None:
            mine.append(course_view(course, teacher, joined=True, historical=left_at is not None))
        elif not query or query in course.name.casefold() or query in course.term.casefold() or query in teacher.casefold():
            available.append(course_view(course, teacher))
    return CourseWorkspace(mine=mine, available=available)


def course_page(
    database: Session, actor: Account, role: Role, section: str, page: int, q: str, *, page_size: int | None = None,
) -> CoursePage:
    teaching = role == Role.TEACHER
    if teaching:
        query = teacher_rows(actor).where(Course.archived_at.is_not(None) if section == "history"
                                          else Course.archived_at.is_(None))
    else:
        query = student_rows(actor)
        if section == "enrol":
            query = query.where(CourseMember.account_id.is_(None), Course.join_mode == JoinMode.OPEN,
                                Course.archived_at.is_(None))
        else:
            historical = or_(CourseMember.left_at.is_not(None), Course.archived_at.is_not(None))
            query = query.where(CourseMember.account_id.is_not(None), historical if section == "history" else ~historical)

    if q and not (teaching and q.casefold() in actor.display_name.casefold()):
        fields = [Course.name, Course.term]
        if not teaching:
            fields.append(Account.display_name)
        query = query.where(or_(*(field.icontains(q, autoescape=True) for field in fields)))

    # Count only matching IDs. Member counts and deletion checks belong to the requested page.
    ids = query.with_only_columns(Course.id, maintain_column_froms=True)
    total = database.scalar(select(func.count()).select_from(ids.subquery()))
    size = page_size if page_size is not None else COURSE_PAGE_SIZE
    pages = max(1, (total + size - 1) // size)
    page = min(page, pages)
    rows = database.execute(query.order_by(Course.id.desc()).offset((page - 1) * size).limit(size))
    items = teaching_views(rows, actor) if teaching else [
        course_view(course, teacher, joined=member is not None, historical=left_at is not None)
        for course, teacher, member, left_at in rows
    ]
    return CoursePage(items=items, page=page, pages=pages, total=total)


def create_course(database: Session, teacher: Account, body: NewCourse) -> CourseView:
    database.refresh(teacher, ["enabled", "deleted_at"], with_for_update=True)
    if not teacher.enabled or teacher.deleted_at is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": "COURSE_FORBIDDEN"})
    key = str(body.request_key)
    course = database.scalar(select(Course).where(Course.teacher_id == teacher.id, Course.request_key == key))
    if course is None:
        course = Course(
            teacher_id=teacher.id, request_key=key, name=body.name, term=body.term, description=body.description,
            join_mode=body.join_mode.value,
            join_code=generate_join_code() if body.join_mode == JoinMode.CODE else None,
            created_at=utc_now(),
        )
        database.add(course)
        database.flush()
    return course_view(course, teacher.display_name, member_count=member_count(database, course.id),
                       can_delete=course.archived_at is None and not course_has_activity(database, course.id))


def join_target(database, student, course_id, code, *, lock=False):
    condition = Course.id == course_id if code is None else Course.join_code == code.code
    query = select(Course).where(condition)
    course = database.scalar(query.with_for_update() if lock else query)
    if course is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail={"code": "COURSE_NOT_FOUND"})
    membership = database.get(CourseMember, (student.id, course.id))
    joined = membership is not None and membership.left_at is None
    expected = JoinMode.OPEN if code is None else JoinMode.CODE
    if not joined and (course.archived_at is not None or course.join_mode != expected):
        raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "COURSE_JOIN_UNAVAILABLE"})
    teacher_name = database.scalar(select(Account.display_name).where(Account.id == course.teacher_id))
    return course, membership, joined, teacher_name


def preview_join(database, student, course_id, code):
    course, _, joined, teacher_name = join_target(database, student, course_id, code)
    scheduled, conflicts, total, key = join_schedule(database, student, course.id) if not joined else (0, [], 0, None)
    return JoinPreview(course=course_view(course, teacher_name, joined=joined), scheduled_count=scheduled,
                       conflicts=conflicts, conflict_count=total, conflict_key=key)


def join_course(database: Session, student: Account, course_id: int | None, code: CodeInput | None,
                conflict_key: str | None = None) -> CourseView:
    course, membership, joined, teacher_name = join_target(database, student, course_id, code, lock=True)
    if not joined:
        _, _, _, current_key = join_schedule(database, student, course.id)
        if current_key is not None and current_key != conflict_key:
            raise HTTPException(status.HTTP_409_CONFLICT, detail={"code": "COURSE_SCHEDULE_CHANGED"})
        set_membership(database, student, course, student, True, "学生自主加入", "self", current=membership)
    return course_view(course, teacher_name, joined=True)
