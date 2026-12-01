from sqlalchemy import or_, select

from ..labs.models import Task, TeachingEvent
from .models import Course, CourseMember


COURSE_SETTINGS_EVENT = "course_updated"


def course_activity_checks(course_id):
    return {
        "members": select(CourseMember.course_id).where(
            CourseMember.course_id == course_id,
        ).correlate(Course).exists(),
        "tasks": select(Task.id).where(Task.course_id == course_id).correlate(Course).exists(),
        "teaching_records": select(TeachingEvent.id).where(
            TeachingEvent.course_id == course_id, TeachingEvent.kind != COURSE_SETTINGS_EVENT,
        ).correlate(Course).exists(),
    }


def course_has_activity_expr(course_id):
    return or_(*course_activity_checks(course_id).values())


def course_has_activity(db, course_id):
    return db.scalar(select(course_has_activity_expr(course_id)))


def course_delete_blockers(db, course):
    if course.archived_at is not None:
        return ["archived"]
    checks = course_activity_checks(course.id)
    present = db.execute(select(*(query.label(kind) for kind, query in checks.items()))).mappings().one()
    return [kind for kind, found in present.items() if found]
