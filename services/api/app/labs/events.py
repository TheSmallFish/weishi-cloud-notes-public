from sqlalchemy import select
from sqlalchemy.orm import Session

from ..accounts.models import Account
from ..courses.models import CourseMember
from .access import utc_now
from .models import Notice, Participation, Task, TeachingEvent


def event(db: Session, actor: Account, course_id: int, kind: str, payload: dict,
          task_id: int | None = None, *, public: bool = False) -> None:
    db.add(TeachingEvent(course_id=course_id, task_id=task_id, actor_id=actor.id, kind=kind,
                         payload=payload, public=public, created_at=utc_now()))


def notify(db: Session, course_id: int, recipients, message: str,
           task_id: int | None = None, version_id: int | None = None) -> None:
    db.add_all([
        Notice(recipient_id=student, course_id=course_id, task_id=task_id, version_id=version_id,
               message=message, created_at=utc_now())
        for student in set(recipients)
    ])


def active_students(db: Session, course_id: int) -> list[int]:
    return list(db.scalars(
        select(CourseMember.account_id).join(Account, Account.id == CourseMember.account_id)
        .where(CourseMember.course_id == course_id, CourseMember.left_at.is_(None), Account.enabled.is_(True))
    ))


def assign(db: Session, task_id: int, student_id: int) -> Participation:
    assignment = db.get(Participation, (task_id, student_id))
    if assignment is None:
        assignment = Participation(task_id=task_id, student_id=student_id, assigned_at=utc_now(), exempt=False)
        db.add(assignment)
    return assignment


def link_new_member(db: Session, course_id: int, student_id: int) -> None:
    tasks = db.scalars(select(Task).where(
        Task.course_id == course_id, Task.status == "published", Task.due_at > utc_now(),
    ))
    for task in tasks:
        if task.selected_students is None or student_id in task.selected_students:
            assign(db, task.id, student_id)


def set_membership(db, actor, course, student, active, reason, source, *, current=None):
    """Apply enrolment and participation changes while the caller holds the course lock."""
    if current is None:
        current = db.get(CourseMember, (student.id, course.id))
    old_active = current is not None and current.left_at is None
    result = {"student_id": student.id, "active": active}
    if active == old_active:
        return result
    if active:
        if current is None:
            db.add(CourseMember(account_id=student.id, course_id=course.id, joined_at=utc_now(), source=source))
        else:
            current.left_at = None
            current.source = source
        link_new_member(db, course.id, student.id)
    else:
        current.left_at = utc_now()
    event(db, actor, course.id, "membership", {**result, "reason": reason, "source": source})
    notify(db, course.id, [student.id], "课程成员关系已更新")
    return result


def task_students(db: Session, task_id: int) -> list[int]:
    return list(db.scalars(select(Participation.student_id).where(Participation.task_id == task_id)))
