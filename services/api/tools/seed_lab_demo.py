"""Prepare one fictitious course for hands-on demonstration in the local demo database."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.accounts.demo_config import demo_password
from app.accounts.models import Account
from app.accounts.service import utc_now
from app.courses.models import Course
from app.database import engine
from app.labs import journal, planning, sessions
from app.labs.events import set_membership
from app.labs.schemas import Definition, JournalInput, MeetingInput, QuizInput, TaskInput


COURSE_CODE = "WEISHI-DEMO-OPTICS"
TEACHER = "DEMO-TEACHER"
STUDENTS = ("2099000001", "DEMO-STUDENT")
DEFINITION = {
    "fields": [{"key": "object", "label": "物距", "unit": "cm"}, {"key": "image", "label": "像距", "unit": "cm"}],
    "steps": ["校准光具座零点", "对准透镜与光屏", "记录至少两组位置"],
    "sections": [{"key": "setup", "label": "实验方法", "required": True},
                 {"key": "result", "label": "结果与误差分析", "required": True}],
    "rubric": [{"key": "raw", "label": "数据完整性", "max_score": 40},
               {"key": "analysis", "label": "分析与结论", "max_score": 60}],
    "require_record": True,
}


def account(db, login):
    row = db.scalar(select(Account).where(Account.login_name == login, Account.enabled.is_(True)))
    if row is None:
        raise SystemExit("演示账号缺失或已停用，请在人员管理中核对。")
    return row


def seed():
    if demo_password() is None:
        raise SystemExit("仅在本机独立演示库初始化演示课程。")
    with Session(engine()) as db, db.begin():
        existing = db.scalar(select(Course).where(Course.institution_code == COURSE_CODE))
        if existing:
            print(f"演示课程已存在，课程编号 {existing.id}。")
            return
        now = datetime.now(timezone.utc)
        teacher = account(db, TEACHER)
        students = [account(db, login) for login in STUDENTS]
        course = Course(
            teacher_id=teacher.id, name="光学测量与数据处理（演示）", term=f"{now.year} 教学演示",
            description="用两组物距、像距练习记录、报告及成绩回看。", join_mode="open",
            institution_code=COURSE_CODE, request_key=str(uuid4()), created_at=utc_now(),
        )
        db.add(course)
        db.flush()
        for student in students:
            set_membership(db, teacher, course, student, True, "教学演示名册", "teacher")
        planning.announcement(db, teacher, course.id, "请先完成小测，再记录物距和像距。实验前核对器材。")
        row = planning.save_task(db, teacher, course.id, TaskInput(
            title="凸透镜焦距测量", detail="移动光屏直到成像清晰。分别记录物距和像距，比较各组结果。",
            due_at=now + timedelta(days=7), definition=Definition.model_validate(DEFINITION),
        ))
        task_id = row["id"]
        planning.publish_task(db, teacher, task_id)
        sessions.save_meeting(db, teacher, task_id, MeetingInput(
            label="教学演示课次", place="演示实验室", starts_at=now, opens_at=now - timedelta(minutes=5),
            closes_at=now + timedelta(days=5),
        ))
        sessions.publish_quiz(db, teacher, task_id, QuizInput(
            questions=[{"prompt": "两组长度读数应记录什么信息？",
                        "options": ["读数和单位", "仅记录仪器名称", "仅记录测量时间"],
                        "correct": 0, "points": 5, "explanation": "带单位的读数便于复查和计算。"}],
            opens_at=now - timedelta(minutes=5), closes_at=now + timedelta(days=5), reveal="after_submit",
        ))
        journal.save_journal(db, students[0], task_id, JournalInput(
            revision=0, rows=[{"values": {"object": 24, "image": 18.2}, "note": "光屏成像清晰"},
                              {"values": {"object": 31, "image": 15.9}, "note": "重新核对刻度"}],
            steps={0, 1}, notes="两次测量以透镜中心为零点。",
        ))
        print(f"已生成演示课程 {course.id}，实验 {task_id}。")


if __name__ == "__main__":
    seed()
