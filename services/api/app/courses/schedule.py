from hashlib import sha256

from sqlalchemy import select

from ..accounts.service import utc_now
from ..labs.access import timestamp
from ..labs.models import ClassMeeting, Participation, Task
from .models import Course, CourseMember
from .schemas import CourseConflict


DISPLAYED_CONFLICTS = 3


def join_schedule(database, student, course_id):
    now = utc_now()
    meetings = select(ClassMeeting, Task.selected_students, Course.name).join(
        Task, Task.id == ClassMeeting.task_id,
    ).join(Course, Course.id == Task.course_id).where(
        Task.status == "published", Course.archived_at.is_(None),
    ).order_by(ClassMeeting.starts_at, ClassMeeting.id)
    prospective = [
        meeting for meeting, selected, _ in database.execute(meetings.where(
            Task.course_id == course_id, Task.due_at > now, ClassMeeting.starts_at >= now,
        ))
        if (selected is None or student.id in selected)
        and (meeting.students is None or student.id in meeting.students)
    ]
    if not prospective:
        return 0, [], 0, None
    enrolled = [
        (meeting, name) for meeting, _, name in database.execute(meetings.join(
            Participation, Participation.task_id == Task.id,
        ).join(CourseMember, CourseMember.course_id == Course.id).where(
            Task.course_id != course_id, Participation.student_id == student.id,
            CourseMember.account_id == student.id, CourseMember.left_at.is_(None),
            ClassMeeting.closes_at > now,
        ))
        if meeting.students is None or student.id in meeting.students
    ]
    conflicts = []
    key = sha256()
    total = 0
    for upcoming in prospective:
        for current, name in enrolled:
            if current.starts_at > max(upcoming.starts_at, upcoming.closes_at):
                break
            if not overlaps(upcoming, current):
                continue
            total += 1
            key.update(f"{upcoming.id}:{upcoming.starts_at}:{upcoming.closes_at}|"
                       f"{current.id}:{current.starts_at}:{current.closes_at};".encode("utf-8"))
            if len(conflicts) < DISPLAYED_CONFLICTS:
                conflicts.append(CourseConflict(course_name=name, course_starts_at=timestamp(upcoming.starts_at),
                                                enrolled_starts_at=timestamp(current.starts_at)))
    return len(prospective), conflicts, total, key.hexdigest() if total else None


def overlaps(first, second):
    if first.starts_at == second.starts_at:
        return True
    earlier, later = (first, second) if first.starts_at < second.starts_at else (second, first)
    return later.starts_at < earlier.closes_at
