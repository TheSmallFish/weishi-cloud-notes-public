"""Append a fictional teaching dataset to the isolated local acceptance database."""

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .site_acceptance import DB_PORT, STATE


TERM = "单机验收·教学样例"
COURSE_PREFIX = "WS-LOCAL-2026"
PRIMARY_COURSE = "航空测量实验·单机验收"
HANDS_ON_TASK = "光电测量·现场登记与报告"
STUDENT_NUMBER_START = 2099200001
STUDENT_COUNT = 144
CLASS_SIZE = 30
PRACTICE_LOGIN = "WS-ACCEPT-STUDENT"


def add_practice_student(db, course, task, password):
    from app.accounts.models import Account, AccountRole, Role
    from app.accounts.service import password_hash
    from app.courses.models import CourseMember
    from app.labs.events import assign
    from app.labs.access import utc_now

    if db.scalar(select(Account.id).where(Account.login_name == PRACTICE_LOGIN)) is not None:
        return
    student = Account(
        login_name=PRACTICE_LOGIN, personnel_id=PRACTICE_LOGIN, display_name="单机验收学生",
        enabled=True, password_hash=password_hash.hash(password), must_change_password=False,
        roles=[AccountRole(role=Role.STUDENT.value)],
    )
    db.add(student)
    db.flush()
    # Give this account just the hands-on task, so the desktop card points to the right experiment.
    db.add(CourseMember(
        account_id=student.id, course_id=course.id, joined_at=utc_now(), source="import",
    ))
    task.selected_students = [*task.selected_students, student.id]
    assign(db, task.id, student.id)


def populate(db, password):
    from app.accounts.models import Account, AccountRole, Role
    from app.accounts.service import password_hash
    from app.courses.models import Course, JoinMode
    from app.courses.service import generate_join_code
    from app.labs import planning, reports, sessions
    from app.labs.events import set_membership
    from app.labs.models import Report, ReportVersion, Task
    from app.labs.schemas import MeetingInput, QuizInput, ReviewInput, TaskInput
    from . import seed_teaching_demo as demo

    primary = db.scalar(select(Course).where(Course.institution_code == COURSE_PREFIX))
    if primary is not None:
        print("教学样例已存在，继续使用已有数据。")
        task = db.scalar(select(Task).where(Task.course_id == primary.id, Task.title == HANDS_ON_TASK).limit(1))
        if task is not None:
            add_practice_student(db, primary, task, password)
            print(f"现场操作：课程 {primary.id}，任务 {task.id}")
        return

    accounts = {
        row.login_name: row for row in db.scalars(select(Account).where(
            Account.login_name.in_(("DEMO-TEACHER", "DEMO-STUDENT", "WSLAB-T01", "WSLAB-T02"))
        ))
    }
    if not {"DEMO-TEACHER", "DEMO-STUDENT"} <= accounts.keys():
        raise SystemExit("请先用 site_acceptance 初始化验收库。")
    teacher = accounts["DEMO-TEACHER"]
    demo_student = accounts["DEMO-STUDENT"]
    students = []
    for index in range(STUDENT_COUNT):
        number = str(STUDENT_NUMBER_START + index)
        section = index // len(demo.STUDENT_NAMES) + 1
        name = f"{demo.STUDENT_NAMES[index % len(demo.STUDENT_NAMES)]}（{section}班）"
        students.append(Account(
            login_name=number, personnel_id=number, display_name=name, enabled=True,
            password_hash=password_hash.hash(password), must_change_password=False,
            roles=[AccountRole(role=Role.STUDENT.value)],
        ))
    db.add_all(students)
    db.flush()

    now = datetime.now(timezone.utc).replace(microsecond=0)
    courses = (
        (PRIMARY_COURSE, "DEMO-TEACHER", JoinMode.CLOSED, demo.AIRFLOW, demo.SENSOR),
        *[(f"{title}·样例", owner, mode, first, second)
          for title, owner, mode, first, second in demo.COURSES],
        ("测量综合训练·开放选课", "DEMO-TEACHER", JoinMode.OPEN, demo.OPTICS, demo.CHARGE),
    )

    for index, (name, owner, mode, first, second) in enumerate(courses):
        owner_account = accounts.get(owner, teacher)
        code = COURSE_PREFIX if index == 0 else f"{COURSE_PREFIX}-{index:02}"
        course = Course(
            teacher_id=owner_account.id, institution_code=code, name=name, term=TERM,
            description="虚构教学样例，包含课次、考勤、小测、实验记录、报告和批阅。",
            join_mode=mode.value, join_code=generate_join_code() if mode == JoinMode.CODE else None,
            request_key=str(uuid4()), created_at=now.replace(tzinfo=None),
        )
        db.add(course)
        db.flush()
        members = [students[(index * 13 + offset) % len(students)] for offset in range(CLASS_SIZE)]
        for student in members:
            set_membership(db, owner_account, course, student, True, "验收教学样例名册", "import")
        if index == 0:
            set_membership(db, teacher, course, demo_student, True, "单机操作账号", "import")
        planning.announcement(db, owner_account, course.id, "实验数据请保留单位，并根据原始读数填写报告结论。")
        for experiment in (first, second):
            demo.add_experiment(db, owner_account, course, members, experiment, index, now)
        if index == 0:
            historical_report = db.execute(
                select(ReportVersion.id).join(Report).join(Task, Task.id == Report.task_id)
                .where(Task.course_id == course.id, Task.title == first.title, Report.student_id == members[4].id)
            ).scalar_one()
            reports.start_review(db, teacher, historical_report)
            reports.save_review(db, teacher, historical_report, ReviewInput(
                marks={"record": 0, "analysis": 0}, feedback="已评定，本次样例记零分。",
                publish=True, request_key=uuid4(),
            ))
            task_id = planning.save_task(db, teacher, course.id, TaskInput(
                title=HANDS_ON_TASK, detail=demo.OPTICS.note, definition=demo.definition(demo.OPTICS),
                due_at=now + timedelta(days=30), students=[demo_student.id],
            ))["id"]
            planning.publish_task(db, teacher, task_id)
            meeting_id = sessions.save_meeting(db, teacher, task_id, MeetingInput(
                label="光电测量·开放签到", place="实验教学中心 B206", starts_at=now + timedelta(hours=1),
                opens_at=now - timedelta(minutes=10), closes_at=now + timedelta(days=14),
            ))["id"]
            sessions.publish_quiz(db, teacher, task_id, QuizInput(
                questions=[{"prompt": "测量物距和像距时，应从哪里开始读数？",
                            "options": ["透镜光心", "光屏外沿", "光具座起点"],
                            "correct": 0, "points": 5, "explanation": "物距和像距都以光心为基准。"}],
                opens_at=now - timedelta(minutes=10), closes_at=now + timedelta(days=14),
                reveal="after_submit",
            ))
            add_practice_student(db, course, db.get(Task, task_id), password)
            print(f"现场操作：课程 {course.id}，任务 {task_id}，课次 {meeting_id}")
        set_membership(db, owner_account, course, members[0], False, "样例成员已结课离班", "import")
        if index == len(courses) - 2:
            planning.archive_course(db, owner_account, course.id, "样例历史课程归档")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state-dir", type=Path, default=STATE, help="验收站点的 .cache/site-acceptance 目录")
    args = parser.parse_args()
    state = args.state_dir.resolve()
    config = dotenv_values(state / ".env")
    expected = {
        "WEISHI_DB_HOST": "127.0.0.1", "WEISHI_DB_PORT": str(DB_PORT),
        "WEISHI_DB_NAME": "weishi_acceptance", "WEISHI_DB_USER": "weishi_acceptance",
    }
    if any(config.get(key) != value for key, value in expected.items()) or not config.get("WEISHI_DB_PASSWORD"):
        parser.error("配置未指向本机独立验收库。")
    os.environ.update(expected, WEISHI_DB_PASSWORD=config["WEISHI_DB_PASSWORD"])

    from app.database import engine, verify_database_schema
    from .seed_teaching_demo import summarize

    with engine().connect() as conn:
        actual = Path(conn.scalar(text("SELECT @@datadir"))).resolve()
        if actual != (state / "mysql/data").resolve():
            parser.error("实际 MySQL 数据目录与验收目录不符。")
    verify_database_schema()
    with (state / "accounts.tsv").open(encoding="utf-8-sig") as file:
        credentials = dict(line.rstrip("\r\n").split("\t", 1) for line in file if "\t" in line)
    with Session(engine()) as db, db.begin():
        populate(db, credentials["DEMO-STUDENT"])
        summarize(db)


if __name__ == "__main__":
    main()
