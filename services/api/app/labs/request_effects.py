"""Keep reversible teaching changes attached to the approval that made them."""

from datetime import datetime

from sqlalchemy import select

from ..courses.models import CourseMember
from .access import fail, timestamp, utc
from .events import assign, set_membership
from .models import ClassMeeting, StudentRequest, TeachingEvent


MAKEUP = "makeup"
APPROVED = "approved"
WITHDRAWAL = "withdrawal"


def makeup_approvals(db, task_id, student_id):
    return db.scalars(select(StudentRequest).where(
        StudentRequest.kind == MAKEUP, StudentRequest.task_id == task_id,
        StudentRequest.student_id == student_id, StudentRequest.status == APPROVED,
        StudentRequest.approval_effect.is_not(None),
    ).order_by(StudentRequest.id.desc())).all()


def release_manual_extension(db, task_id, student_id):
    """A teacher's direct deadline change takes ownership of the current deadline."""
    for request in makeup_approvals(db, task_id, student_id):
        if "extension" in request.approval_effect:
            effect = {**request.approval_effect}
            del effect["extension"]
            request.approval_effect = effect


def release_manual_roster(db, meeting, students):
    if meeting.students == students:
        return
    requests = db.scalars(select(StudentRequest).where(
        StudentRequest.kind == MAKEUP, StudentRequest.status == APPROVED,
        StudentRequest.task_id == meeting.task_id,
        StudentRequest.approval_effect["makeup_id"].as_integer() == meeting.id,
        StudentRequest.approval_effect["roster_added"].as_boolean().is_(True),
    ))
    for request in requests:
        if students is None or request.student_id not in students:
            request.approval_effect = {**request.approval_effect, "roster_added": False}


def makeup_meeting(db, request, meeting_id):
    meeting = db.get(ClassMeeting, meeting_id) if meeting_id is not None else None
    if meeting is None or meeting.kind != MAKEUP or meeting.task_id != request.task_id:
        fail("MAKEUP_REQUIRED", 422)
    return meeting


def undo_booking(meeting, request, peers):
    if meeting is None or meeting.students is None or request.student_id not in meeting.students:
        return
    remaining = next((peer for peer in peers if peer.approval_effect["makeup_id"] == meeting.id), None)
    if remaining is not None:
        remaining.approval_effect = {**remaining.approval_effect, "roster_added": True}
    else:
        # Recorded attendance remains attached to the original class meeting.
        meeting.students = [student for student in meeting.students if student != request.student_id]


def undo_extension(assignment, request, peers, extension):
    if extension is None:
        return
    successor = next((peer for peer in peers
                      if peer.approval_effect.get("extension", {}).get("previous_request") == request.id), None)
    if successor is not None:
        successor.approval_effect = {**successor.approval_effect, "extension": {
            **successor.approval_effect["extension"], "before": extension["before"],
            "previous_request": extension["previous_request"],
        }}
    elif timestamp(assignment.extension_at) == extension["after"]:
        previous = extension["before"]
        assignment.extension_at = utc(datetime.fromisoformat(previous)) if previous else None


def apply_extension(assignment, peers, deadline):
    before = timestamp(assignment.extension_at)
    after = timestamp(utc(deadline))
    if before == after:
        return None
    previous_requests = {peer.approval_effect.get("extension", {}).get("previous_request") for peer in peers}
    previous = next((peer for peer in peers if peer.id not in previous_requests
                     and peer.approval_effect.get("extension", {}).get("after") == before
                     and "extension" in peer.approval_effect), None)
    assignment.extension_at = utc(deadline)
    return {"before": before, "after": after, "previous_request": previous.id if previous else None}


def apply_makeup_decision(db, request, body):
    target = makeup_meeting(db, request, body.makeup_id) if body.approved else None
    peers = [peer for peer in makeup_approvals(db, request.task_id, request.student_id) if peer.id != request.id]
    if request.status == APPROVED:
        assignment = assign(db, request.task_id, request.student_id)
        effect = request.approval_effect
        if effect is None:
            correction = body.legacy_makeup
            if correction is None:
                fail("LEGACY_MAKEUP_REVIEW_REQUIRED", 422)
            if correction.meeting_id is not None:
                undo_booking(makeup_meeting(db, request, correction.meeting_id), request, peers)
            if correction.restore_extension:
                release_manual_extension(db, request.task_id, request.student_id)
                assignment.extension_at = utc(correction.extension_at) if correction.extension_at else None
        else:
            if effect["roster_added"]:
                undo_booking(db.get(ClassMeeting, effect["makeup_id"]), request, peers)
            undo_extension(assignment, request, peers, effect.get("extension"))
    if target is None:
        return None

    roster_added = target.students is not None and request.student_id not in target.students
    if roster_added:
        target.students = [*target.students, request.student_id]
    effect = {"makeup_id": target.id, "roster_added": roster_added}
    if body.extension_at is not None:
        assignment = assign(db, request.task_id, request.student_id)
        extension = apply_extension(assignment, peers, body.extension_at)
        if extension is not None:
            effect["extension"] = extension
    return effect


def latest_membership_event(db, request):
    return db.scalar(select(TeachingEvent).where(
        TeachingEvent.course_id == request.course_id, TeachingEvent.kind == "membership",
        TeachingEvent.payload["student_id"].as_integer() == request.student_id,
    ).order_by(TeachingEvent.id.desc()).limit(1))


def legacy_withdrawal_matches(db, request, change):
    if change.payload.get("source") != WITHDRAWAL or change.payload.get("active") is not False:
        return False
    decision_id = db.scalar(select(TeachingEvent.id).where(
        TeachingEvent.course_id == request.course_id, TeachingEvent.kind == "request_decided",
        TeachingEvent.payload["request_id"].as_integer() == request.id,
        TeachingEvent.payload["before"]["status"].as_string() != APPROVED,
        TeachingEvent.payload["after"]["status"].as_string() == APPROVED,
    ).order_by(TeachingEvent.id.desc()).limit(1))
    if decision_id is None:
        return False
    previous = db.scalar(select(TeachingEvent.id).where(
        TeachingEvent.course_id == request.course_id, TeachingEvent.id < decision_id,
    ).order_by(TeachingEvent.id.desc()).limit(1))
    return previous == change.id


def apply_withdrawal_decision(db, actor, course, request, student, body):
    member = db.get(CourseMember, (student.id, course.id))
    if body.approved:
        if member is not None and member.left_at is None:
            set_membership(db, actor, course, student, False, body.decision, WITHDRAWAL, current=member)
            db.flush()
            return {"membership_event_id": latest_membership_event(db, request).id}
        return request.approval_effect if request.status == APPROVED else {}
    if request.status == APPROVED and member is not None and member.left_at is not None:
        change = latest_membership_event(db, request)
        effect = request.approval_effect
        matches = change is not None and (
            legacy_withdrawal_matches(db, request, change) if effect is None
            else change.id == effect.get("membership_event_id")
        )
        if matches:
            set_membership(db, actor, course, student, True, body.decision, "correction", current=member)
    return None
