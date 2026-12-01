"""Replace the dedicated local demo database with a fictional teaching semester."""

import argparse
import csv
from io import StringIO
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.accounts.demo_config import demo_password
from app.accounts.models import Account, AccountRole, Role
from app.accounts.seed_demo import CREDENTIALS, DEMO_ACCOUNTS
from app.accounts.service import password_hash
from app.courses.models import Course, CourseMember, JoinMode
from app.courses.service import generate_join_code
from app.database import Base, engine
from app.labs import imports, journal, planning, reports, sessions
from app.labs.events import set_membership
from app.labs.models import ClassMeeting, ImportBatch, Journal, Notice, Quiz, Report, ReportVersion, Task, Template
from app.labs.schemas import (
    Answers, AttendanceInput, Definition, JournalInput, MeetingInput, QuizInput,
    ReportDraft, ReturnInput, ReviewInput, SubmitInput, TaskInput, TemplateInput,
)

TERM = "2026秋季·综合演示"
STUDENT_NAMES = (
    "周予航", "许知远", "林佳宁", "蒋亦晨", "陆可欣", "郑明澈", "沈子衡", "唐思齐", "秦书予",
    "宋宇恒", "何以宁", "方景行", "邱若琳", "程雨桐", "任昊辰", "苏向晚", "叶清禾", "吴星泽",
    "温子墨", "罗宁远", "郭舒言", "江辰逸", "余宛晴", "顾之遥", "章修远", "彭梓萱", "杨云舟",
    "陶乐瑶", "傅景澄", "白语桐", "赵辰熙", "韩允之", "夏知秋", "徐嘉树", "谢晨希", "杜亦宁",
)
TEACHERS = (
    ("WSLAB-T01", "梁思源（演示）"),
    ("WSLAB-T02", "高明远（演示）"),
    ("WSLAB-T03", "陈嘉妍（演示）"),
)
CLASS_SIZE = 12
STUDENTS_WITH_RECORDS = 8
COURSE_CODE_PREFIX = "WSLAB-2026"


@dataclass(frozen=True)
class Experiment:
    title: str
    fields: tuple[tuple[str, str], tuple[str, str]]
    samples: tuple[tuple[float, float], ...]
    note: str
    conclusion: str


OPTICS = Experiment("凸透镜焦距测量", (("物距", "cm"), ("像距", "cm")),
    ((30, 60.2), (40, 40.1), (50, 33.1), (60, 30.2)),
    "从透镜中心读数，移动光屏直到像最清晰。",
    "按 f=uv/(u+v) 计算，四次结果约为 20 cm。主要误差来自成像清晰度判断和读数视差。")
RESISTANCE = Experiment("伏安法测电阻", (("电流", "mA"), ("电压", "V")),
    ((10, 0.99), (20, 2.01), (30, 3.00), (40, 3.99)),
    "先确认量程，再逐级升高电压并等待读数稳定。",
    "电压与电流近似成线性关系，斜率折算约 100 Ω。接触电阻和读数分辨率影响拟合。")
SENSOR = Experiment("温度传感器线性标定", (("参考温度", "℃"), ("输出电压", "V")),
    ((20, 0.202), (30, 0.303), (40, 0.401), (50, 0.503)),
    "每个温度点等待温度稳定后记录参考值和传感器输出。",
    "灵敏度约 10 mV/℃。读数间隔不足时，热平衡误差会抬高残差。")
SPRING = Experiment("弹簧刚度测量", (("载荷", "N"), ("伸长量", "mm")),
    ((1, 4.9), (2, 10.1), (3, 15.0), (4, 20.1)),
    "逐级加载，待读数稳定后测量相对空载位置的伸长量。",
    "在本次载荷范围内，刚度约为 200 N/m。卸载后应复查零点。")
AIRFLOW = Experiment("皮托管测风速", (("压差", "Pa"), ("参考风速", "m/s")),
    ((15, 5.0), (38, 8.0), (86, 12.0), (154, 16.0)),
    "探头与来流对齐，按风机档位记录动压和参考风速。",
    "压差近似与风速平方成正比。探头姿态偏差和湍流会引起读数波动。")
VIBRATION = Experiment("转子振动频率测量", (("转速", "r/min"), ("主频", "Hz")),
    ((600, 10.0), (900, 15.0), (1200, 20.1), (1500, 25.1)),
    "保持传感器位置固定，记录各转速下频谱的主峰。",
    "主频约为转速除以 60。底座刚度和传感器固定质量影响峰值。")
CHARGE = Experiment("电容充电特性", (("充电时间", "s"), ("电容电压", "V")),
    ((1, 1.98), (2, 3.14), (3, 3.89), (4, 4.32)),
    "每次测量前充分放电，接通电路后按秒记录电压。",
    "读数接近时间常数为 2 s 的指数充电曲线。开关动作与秒表起点有同步误差。")

COURSES = (
    ("物理实验·基础光学", "DEMO-TEACHER", JoinMode.OPEN, OPTICS, SENSOR),
    ("电工电子实验·电路测量", "DEMO-TEACHER", JoinMode.CODE, RESISTANCE, CHARGE),
    ("工程实验·弹性与振动", "DEMO-TEACHER", JoinMode.OPEN, SPRING, VIBRATION),
    ("航空测量实验·风洞基础", "WSLAB-T01", JoinMode.CLOSED, AIRFLOW, SENSOR),
    ("仪器实验·温度标定", "DEMO-TEACHER", JoinMode.OPEN, SENSOR, RESISTANCE),
    ("机电实验·振动信号", "DEMO-TEACHER", JoinMode.OPEN, VIBRATION, SPRING),
    ("传感器实验·压力测量", "WSLAB-T02", JoinMode.CODE, AIRFLOW, RESISTANCE),
    ("物理实验·电容与成像", "DEMO-TEACHER", JoinMode.OPEN, CHARGE, OPTICS),
    ("实验技能训练·量程与标定", "DEMO-TEACHER", JoinMode.CODE, RESISTANCE, SENSOR),
    ("工程实验·往期测量复盘", "DEMO-TEACHER", JoinMode.CLOSED, SPRING, OPTICS),
)
EXPERIMENTS = (OPTICS, RESISTANCE, SENSOR, SPRING, AIRFLOW, VIBRATION, CHARGE)


def definition(experiment):
    return Definition(
        fields=[{"key": key, "label": label, "unit": unit}
                for key, (label, unit) in zip(("input", "response"), experiment.fields)],
        steps=["检查设备并完成调零", "按四个测量点记录原始读数", "核查单位与离群点"],
        sections=[{"key": "method", "label": "实验方法"}, {"key": "result", "label": "结果与误差分析"}],
        rubric=[{"key": "record", "label": "原始记录", "max_score": 40},
                {"key": "analysis", "label": "结果与分析", "max_score": 60}],
        require_record=True,
    )


def add_accounts(db, password):
    rows = list(DEMO_ACCOUNTS)
    rows.extend((login, login, name, (Role.TEACHER,), True) for login, name in TEACHERS)
    rows.extend((str(2099100001 + index), str(2099100001 + index), name, (Role.STUDENT,), True)
                for index, name in enumerate(STUDENT_NAMES))
    accounts = {
        login: Account(login_name=login, personnel_id=identifier, display_name=name, enabled=enabled,
                       password_hash=password_hash.hash(password), must_change_password=False,
                       roles=[AccountRole(role=role.value) for role in roles])
        for login, identifier, name, roles, enabled in rows
    }
    db.add_all(accounts.values())
    db.flush()
    return accounts


def add_report(db, teacher, student, task_id, experiment, index, now):
    readings = [{"values": {"input": x, "response": round(y * (1 + (index - 2) * 0.002), 3)},
                 "note": "重复读数已核对" if row == 2 else ""}
                for row, (x, y) in enumerate(experiment.samples)]
    record = journal.save_journal(db, student, task_id, JournalInput(
        revision=0, rows=readings, steps={0, 1, 2}, notes=experiment.note,
    ))
    draft = reports.save_report(db, student, task_id, ReportDraft(
        revision=0, sections={"method": experiment.note, "result": experiment.conclusion},
    ))
    if index == STUDENTS_WITH_RECORDS - 1:
        return
    result = reports.submit_report(db, student, task_id, SubmitInput(
        draft_revision=draft["revision"], journal_revision=record["revision"], request_key=uuid4(),
    ))
    if index == 0:
        corrected = reports.save_report(db, student, task_id, ReportDraft(
            revision=draft["revision"],
            sections={"method": experiment.note, "result": experiment.conclusion + " 图表已补充测量单位。"},
        ))
        result = reports.submit_report(db, student, task_id, SubmitInput(
            draft_revision=corrected["revision"], journal_revision=record["revision"], request_key=uuid4(),
        ))
    if index in (4, 5):
        return
    reports.start_review(db, teacher, result["id"])
    if index == 6:
        reports.return_report(db, teacher, result["id"], ReturnInput(
            note="请补充单位换算过程，并说明读数偏差对结论的影响。", due_at=now + timedelta(days=5),
        ))
        return
    reports.save_review(db, teacher, result["id"], ReviewInput(
        marks={"record": 35 + index, "analysis": 50 + index},
        feedback="记录和单位完整。建议附拟合图，并在结论中交代仪器分辨率。",
        publish=index < 3, request_key=uuid4(),
    ))


def add_experiment(db, teacher, course, members, experiment, index, now):
    task = planning.save_task(db, teacher, course.id, TaskInput(
        title=experiment.title, detail=experiment.note, definition=definition(experiment),
        due_at=now + timedelta(days=10 + index),
    ))
    task_id = task["id"]
    planning.publish_task(db, teacher, task_id)
    meeting = sessions.save_meeting(db, teacher, task_id, MeetingInput(
        label="第一组现场实验", place="实验教学中心 B" + str(201 + index), starts_at=now + timedelta(hours=1),
        opens_at=now - timedelta(minutes=10), closes_at=now + timedelta(days=3),
    ))
    sessions.save_meeting(db, teacher, task_id, MeetingInput(
        label="第二组现场实验", place="实验教学中心 B" + str(201 + index),
        starts_at=now + timedelta(days=4), opens_at=now + timedelta(days=4, minutes=-10),
        closes_at=now + timedelta(days=4, hours=2),
    ))
    question = {"prompt": "本实验比较各测量点前，需要优先核对什么？",
                "options": ["变量单位和仪器零点", "试验台编号", "报告文件名"],
                "correct": 0, "points": 5, "explanation": "单位和零点一致，才能比较各组测量结果。"}
    quiz = QuizInput(questions=[question], opens_at=now - timedelta(minutes=10),
        closes_at=now + timedelta(days=3), reveal="after_submit")
    sessions.publish_quiz(db, teacher, task_id, quiz)
    for position, student in enumerate(members[:STUDENTS_WITH_RECORDS]):
        status_name = ("present", "present", "present", "late", "present", "excused", "late", "absent")[position]
        sessions.update_attendance(db, teacher, task_id, meeting["id"], student.id, AttendanceInput(
            status=status_name, reason="综合演示记录",
        ))
        sessions.answer_quiz(db, student, task_id, Answers(answers={0: 1 if position == 6 else 0}), submit=True)
        add_report(db, teacher, student, task_id, experiment, position, now)


def add_import_previews(db, admin, students):
    def batch(filename, rows):
        output = StringIO(newline="")
        csv.writer(output).writerows([["账号", "姓名", "角色", "状态"], *rows])
        imports.preview(db, admin, "people", TERM, filename, output.getvalue().encode("utf-8-sig"))

    batch("综合演示学生名册.csv", [(student.login_name, student.display_name, "学生", "启用") for student in students])
    batch("增补人员预检.csv", [("2099100037", "李思行", "学生", "启用"),
                          ("2099100038", "顾韵竹", "学生", "启用")])
    batch("角色错误样例.csv", [("2099100039", "陈昕宜", "访客", "启用")])


def populate(db, password):
    accounts = add_accounts(db, password)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    new_students = [accounts[str(2099100001 + index)] for index in range(len(STUDENT_NAMES))]
    add_import_previews(db, accounts["DEMO-ADMIN"], new_students)
    for experiment in EXPERIMENTS:
        planning.save_template(db, accounts["DEMO-ADMIN"], TemplateInput(
            title=experiment.title, detail=experiment.note, definition=definition(experiment),
        ))
    for index in range(len(COURSES) - 1, -1, -1):
        title, owner, join_mode, first, second = COURSES[index]
        teacher = accounts[owner]
        code = f"{COURSE_CODE_PREFIX}-{index + 1:02d}"
        course = Course(
            teacher_id=teacher.id, institution_code=code, name=title, term=TERM,
            description="按班组开展实验，查看考勤与小测，提交原始读数和实验报告。",
            join_mode=join_mode.value, join_code=generate_join_code() if join_mode == JoinMode.CODE else None,
            request_key=str(uuid4()), created_at=now.replace(tzinfo=None) - timedelta(days=15 + index),
        )
        db.add(course)
        db.flush()
        start = index * 5
        members = [new_students[(start + offset) % len(new_students)] for offset in range(CLASS_SIZE)]
        if index <= 1:
            members.append(accounts["2099000001"])
        if index == 0 or index == len(COURSES) - 1:
            members.insert(0, accounts["DEMO-STUDENT"])
        for student in members:
            set_membership(db, teacher, course, student, True, "综合演示学期名册", "import")
        for message in (
            "请在课前核对实验地点并完成小测。",
            "提交报告时附上原始读数，图表标注变量及单位。",
        ):
            planning.announcement(db, teacher, course.id, message)
        for experiment in (first, second):
            add_experiment(db, teacher, course, members, experiment, index, now)
        if index >= len(COURSES) - 1:
            planning.archive_course(db, teacher, course.id, "综合演示历史课程")
        else:
            planning.save_task(db, teacher, course.id, TaskInput(title=second.title + "（补充练习草稿）",
                detail=second.note, definition=definition(second), due_at=now + timedelta(days=18)))
    return accounts


def summarize(db):
    for label, model in (
        ("账号", Account), ("课程", Course), ("课程成员关系", CourseMember), ("实验任务", Task),
        ("课次", ClassMeeting), ("小测", Quiz), ("原始记录", Journal), ("实验模板", Template),
        ("消息", Notice), ("导入批次", ImportBatch), ("正式报告版本", ReportVersion),
    ):
        print(f"{label}: {db.scalar(select(func.count()).select_from(model))}")
    print("报告状态:", dict(Counter(db.scalars(select(Report.state)))))


def replace_data(dry_run):
    password = demo_password()
    if password is None:
        raise SystemExit("此命令仅能操作本机独立演示库 weishi_uc01_demo。")
    with Session(engine()) as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))
        accounts = populate(db, password)
        summarize(db)
        if dry_run:
            db.rollback()
            print("演练通过，旧数据保留。")
            return
        db.commit()
    CREDENTIALS.parent.mkdir(exist_ok=True)
    CREDENTIALS.write_text("登录账号\t初始密码\n" +
        "\n".join(f"{login}\t{password}" for login in accounts) + "\n", encoding="utf-8")
    print("旧演示记录已清除，综合演示数据已写入。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace-local-demo", action="store_true", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    replace_data(args.dry_run)
