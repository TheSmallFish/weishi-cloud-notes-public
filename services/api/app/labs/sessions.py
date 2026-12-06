import secrets
from collections import defaultdict

from sqlalchemy import select

from ..accounts.models import Account, Role
from .access import active_course, fail, require_role, student_task, task_scope, timestamp, utc, utc_now, writable_task
from .events import event, notify, task_students
from .models import Checkin, ClassMeeting, Participation, Quiz, QuizAttempt, QuizBankQuestion
from .request_effects import release_manual_roster


SIGN_IN_CODE_BYTES = 4


def meeting_view(row, teacher, result=None):
    return {"id": row.id, "task_id": row.task_id, "label": row.label, "place": row.place, "kind": row.kind,
            "starts_at": timestamp(row.starts_at), "opens_at": timestamp(row.opens_at),
            "closes_at": timestamp(row.closes_at), "code": row.code if teacher else None,
            "students": row.students if teacher else None, "attendance": result}


def attendance_status(row, meeting):
    if row is not None:
        return row.status
    if utc_now() >= meeting.closes_at:
        return "unverified"
    return "pending"


def meetings_for(db, task, actor, teacher):
    items = db.scalars(select(ClassMeeting).where(ClassMeeting.task_id == task.id).order_by(ClassMeeting.starts_at))
    checkins = select(Checkin).join(ClassMeeting).where(ClassMeeting.task_id == task.id)
    if not teacher:
        checkins = checkins.where(Checkin.student_id == actor.id)
    by_meeting = defaultdict(dict)
    for record in db.scalars(checkins):
        by_meeting[record.meeting_id][record.student_id] = record
    result = []
    for meeting in items:
        records = by_meeting.get(meeting.id, {})
        if teacher:
            assigned = set(task_students(db, task.id) if meeting.students is None else meeting.students)
            roster = db.execute(select(Account.id, Account.display_name)
                                .where(Account.id.in_(assigned | records.keys())).order_by(Account.id)).all()
            view = meeting_view(meeting, True)
            view["roster"] = [
                {"id": account_id, "name": name, "historical": account_id not in assigned,
                 "status": attendance_status(records.get(account_id), meeting)}
                for account_id, name in roster
            ]
            result.append(view)
        else:
            assigned = meeting.students is None or actor.id in meeting.students
            record = records.get(actor.id)
            if assigned or record is not None:
                result.append({**meeting_view(meeting, False, attendance_status(record, meeting)),
                               "historical": not assigned})
    return result


def save_meeting(db, actor, task_id, body, meeting_id=None):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status != "published":
        fail("TASK_LOCKED")
    participants = task_students(db, task_id)
    if body.students is not None and not set(body.students) <= set(participants):
        fail("INVALID_PARTICIPANTS", 422)
    previous = None
    if meeting_id is not None:
        row = db.get(ClassMeeting, meeting_id)
        if row is None or row.task_id != task.id:
            fail("NOT_FOUND", 404)
        if not body.reason:
            fail("REASON_REQUIRED", 422)
        if body.students is not None:
            removed = select(Checkin.student_id).where(
                Checkin.meeting_id == row.id, Checkin.student_id.not_in(body.students),
            )
            if row.students is not None:
                removed = removed.where(Checkin.student_id.in_(row.students))
            if db.scalar(removed.limit(1)) is not None:
                fail("ATTENDANCE_ROSTER_LOCKED")
        release_manual_roster(db, row, body.students)
        previous = meeting_view(row, True)
    else:
        row = ClassMeeting(task_id=task_id)
        db.add(row)
    row.label, row.place, row.kind, row.students = body.label, body.place, body.kind, body.students
    row.starts_at, row.opens_at, row.closes_at = utc(body.starts_at), utc(body.opens_at), utc(body.closes_at)
    row.code = secrets.token_hex(SIGN_IN_CODE_BYTES).upper()
    db.flush()
    public_view = meeting_view(row, False)
    event(db, actor, course.id, "meeting_updated" if previous else "meeting_created",
          {"before": {key: value for key, value in previous.items() if key not in ("code", "students")} if previous else None,
           "after": public_view, "reason": body.reason}, task.id, public=True)
    notify(db, course.id, participants if row.students is None else row.students, f"课次安排：{row.label}", task.id)
    return meeting_view(row, True)


def check_in(db, actor, task_id, meeting_id, code):
    task, course, member, _ = student_task(db, actor, task_id, lock=True)
    meeting = db.get(ClassMeeting, meeting_id)
    if meeting is None or meeting.task_id != task.id:
        fail("NOT_FOUND", 404)
    row = db.get(Checkin, (meeting.id, actor.id))
    if row is not None:
        return {"status": row.status, "saved_at": timestamp(row.updated_at)}
    if meeting.students is not None and actor.id not in meeting.students:
        fail("NOT_FOUND", 404)
    writable_task(task, course, member)
    now = utc_now()
    if not meeting.opens_at <= now < meeting.closes_at or not secrets.compare_digest(meeting.code.encode(), code.encode()):
        fail("CHECKIN_INVALID")
    db.add(Checkin(meeting_id=meeting_id, student_id=actor.id, status="present", updated_at=now, actor_id=actor.id))
    return {"status": "present", "saved_at": timestamp(now)}


def set_attendance(db, actor, course, meeting, student_id, status, reason):
    row = db.get(Checkin, (meeting.id, student_id))
    if row is None and (db.get(Participation, (meeting.task_id, student_id)) is None or (
        meeting.students is not None and student_id not in meeting.students
    )):
        fail("INVALID_PARTICIPANTS", 422)
    before = row.status if row else None
    if row is None:
        row = Checkin(meeting_id=meeting.id, student_id=student_id)
        db.add(row)
    row.status, row.actor_id, row.updated_at = status, actor.id, utc_now()
    event(db, actor, course.id, "attendance_updated", {"meeting_id": meeting.id, "student_id": student_id,
          "before": before, "after": status, "reason": reason}, meeting.task_id)
    notify(db, course.id, [student_id], f"考勤结果已更新：{meeting.label}", meeting.task_id)
    return {"status": status}


def update_attendance(db, actor, task_id, meeting_id, student_id, body):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    meeting = db.get(ClassMeeting, meeting_id)
    if meeting is None or meeting.task_id != task.id:
        fail("NOT_FOUND", 404)
    return set_attendance(db, actor, course, meeting, student_id, body.status, body.reason)


def bank_questions(db, actor):
    require_role(actor, Role.TEACHER)
    return [{"id": row.id, "question": row.content} for row in db.scalars(
        select(QuizBankQuestion).where(QuizBankQuestion.teacher_id == actor.id).order_by(QuizBankQuestion.id.desc())
    )]


def save_bank_question(db, actor, body, question_id=None):
    require_role(actor, Role.TEACHER)
    if question_id is None:
        row = QuizBankQuestion(teacher_id=actor.id)
        db.add(row)
    else:
        row = db.get(QuizBankQuestion, question_id, with_for_update=True)
        if row is None or row.teacher_id != actor.id:
            fail("NOT_FOUND", 404)
    row.content = body.model_dump(mode="json")
    db.flush()
    return {"id": row.id, "question": row.content}


def import_bank_questions(db, actor, questions):
    require_role(actor, Role.TEACHER)
    db.get(Account, actor.id, with_for_update=True)
    existing = bank_questions(db, actor)
    contents = [row["question"] for row in existing]
    added = []
    for question in questions:
        content = question.model_dump(mode="json")
        if content not in contents:
            contents.append(content)
            added.append(QuizBankQuestion(teacher_id=actor.id, content=content))
    db.add_all(added)
    db.flush()
    return [{"id": row.id, "question": row.content} for row in reversed(added)]


def delete_bank_question(db, actor, question_id):
    require_role(actor, Role.TEACHER)
    row = db.get(QuizBankQuestion, question_id, with_for_update=True)
    if row is None or row.teacher_id != actor.id:
        fail("NOT_FOUND", 404)
    db.delete(row)


def publish_quiz(db, actor, task_id, body):
    task, course, _, _, _ = task_scope(db, actor, task_id, lock=True, teacher=True)
    active_course(course)
    if task.status != "published" or utc(body.closes_at) <= utc_now():
        fail("INVALID_DEADLINE", 422)
    if db.get(Quiz, task_id) is not None:
        fail("QUIZ_PUBLISHED")
    row = Quiz(task_id=task_id, questions=[question.model_dump(mode="json") for question in body.questions],
               opens_at=utc(body.opens_at), closes_at=utc(body.closes_at), reveal=body.reveal)
    db.add(row)
    event(db, actor, course.id, "quiz_published", {}, task.id, public=True)
    notify(db, course.id, task_students(db, task.id), f"课前小测已发布：{task.title}", task.id)
    return quiz_view(row, None, True)


def quiz_view(quiz, attempt, teacher):
    now = utc_now()
    submitted = attempt is not None and attempt.submitted_at is not None
    reveal = teacher or (submitted and (quiz.reveal == "after_submit" or now >= quiz.closes_at))
    open_now = quiz.opens_at <= now < quiz.closes_at
    questions = quiz.questions if teacher else [
        {key: value for key, value in question.items()
         if reveal or key not in ("correct", "explanation")}
        for question in quiz.questions
    ] if open_now or submitted else []
    return {
        "questions": questions, "opens_at": timestamp(quiz.opens_at), "closes_at": timestamp(quiz.closes_at),
        "reveal": quiz.reveal, "open": open_now, "answers": attempt.answers if attempt else {},
        "submitted_at": timestamp(attempt.submitted_at) if submitted else None,
        "score": attempt.score if reveal and submitted else None,
        "max_score": sum(question["points"] for question in quiz.questions),
    }


def answer_quiz(db, actor, task_id, body, submit):
    task, course, member, _ = student_task(db, actor, task_id, lock=True)
    quiz = db.get(Quiz, task.id)
    if quiz is None:
        fail("NOT_FOUND", 404)
    attempt = db.get(QuizAttempt, (task_id, actor.id))
    if attempt and attempt.submitted_at is not None:
        if submit:
            return quiz_view(quiz, attempt, False)
        fail("QUIZ_ALREADY_SUBMITTED")
    writable_task(task, course, member)
    if not quiz.opens_at <= utc_now() < quiz.closes_at:
        fail("QUIZ_NOT_OPEN")
    if any(index < 0 or index >= len(quiz.questions) or value < 0 or value >= len(quiz.questions[index]["options"])
           for index, value in body.answers.items()):
        fail("INVALID_INPUT", 422)
    if submit and len(body.answers) != len(quiz.questions):
        fail("QUIZ_INCOMPLETE", 422)
    if attempt is None:
        attempt = QuizAttempt(task_id=task_id, student_id=actor.id)
        db.add(attempt)
    attempt.answers = {str(key): value for key, value in body.answers.items()}
    if submit:
        attempt.submitted_at = utc_now()
        attempt.score = sum(quiz.questions[key]["points"] for key, value in body.answers.items()
                            if quiz.questions[key]["correct"] == value)
    return quiz_view(quiz, attempt, False)
