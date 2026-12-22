import csv
from collections import Counter, defaultdict
from io import BytesIO, StringIO
from itertools import chain
from urllib.parse import quote
from xml.sax.saxutils import escape

from fastapi import Response
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer
from sqlalchemy import func, select

from ..accounts.models import Account
from ..courses.models import CourseMember
from .access import course_scope, fail, find_report, student_task, task_scope, timestamp, utc_now
from .journal import journal_data, materials_for
from .models import Checkin, ClassMeeting, Journal, Material, Participation, Quiz, QuizAttempt, Report, ReportVersion, Review, Task, TeachingEvent
from .planning import report_owed, task_view
from .reports import receipt, report_view, version_scope
from .schemas import JOURNAL_MAX_ROWS
from .sessions import attendance_status, meetings_for, quiz_view


PDF_FONT = "STSong-Light"
pdfmetrics.registerFont(UnicodeCIDFont(PDF_FONT))


def report_queue(db, task):
    reports = db.execute(
        select(Report, Account.display_name, ReportVersion).join(Account, Account.id == Report.student_id)
        .join(ReportVersion, (ReportVersion.report_id == Report.id) &
              (ReportVersion.number == Report.active_number))
        .where(Report.task_id == task.id, Report.active_number > 0).order_by(Report.id)
    )
    now = utc_now()
    result = []
    for report, student, row in reports:
        result.append({"student": student, "student_id": report.student_id, "state": report.state,
                       **receipt(row), "return_due": timestamp(report.return_due),
                       "return_overdue": report.state == "returned" and report.return_due is not None
                       and now >= report.return_due})
    return result


def task_detail(db, actor, task_id):
    task, course, teacher, member, assignment = task_scope(db, actor, task_id)
    events = select(TeachingEvent).where(TeachingEvent.task_id == task.id).order_by(TeachingEvent.id.desc())
    if not teacher:
        events = events.where(TeachingEvent.public.is_(True))
    quiz = db.get(Quiz, task.id)
    report = None if teacher else find_report(db, task.id, actor.id)
    result = {
        **task_view(task, assignment, report), "course_name": course.name, "archived": course.archived_at is not None,
        "teacher": teacher, "active": teacher or member.left_at is None,
        "resources": materials_for(db, task.id, "task"),
        "meetings": meetings_for(db, task, actor, teacher),
        "history": [{"kind": item.kind, "payload": item.payload, "at": timestamp(item.created_at)}
                    for item in db.scalars(events)],
        "quiz": quiz_view(quiz, None if teacher else db.get(QuizAttempt, (task.id, actor.id)), teacher) if quiz else None,
    }
    if teacher:
        result["reports"] = report_queue(db, task)
        assignments = db.scalars(select(Participation).where(
            Participation.task_id == task.id,
        ).order_by(Participation.student_id))
        result["participant_settings"] = {
            item.student_id: {"extension_at": timestamp(item.extension_at), "exempt": item.exempt}
            for item in assignments
        }
        result["participants"] = list(result["participant_settings"])
    else:
        result["journal"] = journal_data(db.get(Journal, (task.id, actor.id)))
        result["journal_row_limit"] = JOURNAL_MAX_ROWS
        result["images"] = materials_for(db, task.id, "journal", actor.id)
        result["report_files"] = materials_for(db, task.id, "report", actor.id)
        result["report"] = report_view(report)
        result["versions"] = [
            receipt(row) for row in db.scalars(select(ReportVersion).where(
                ReportVersion.report_id == report.id).order_by(ReportVersion.number.desc())
            )
        ] if report else []
    return result


def member_filters(course_id, scope, student_id=None):
    filters = [CourseMember.course_id == course_id]
    if student_id is not None:
        filters.append(CourseMember.account_id == student_id)
    if scope == "active":
        filters.append(CourseMember.left_at.is_(None))
    if scope == "historical":
        filters.append(CourseMember.left_at.is_not(None))
    return filters


def progress_rows(db, course, tasks, scope, student_id=None):
    course_id = course.id
    statuses = {task.id: task.status for task in tasks}
    task_ids = list(statuses)
    by_task = defaultdict(list)
    if not task_ids:
        return by_task

    filters = member_filters(course_id, scope, student_id)
    query = (select(Participation, Account, CourseMember.left_at, Report.state, Review.score, QuizAttempt)
             .join(Account, Account.id == Participation.student_id)
             .join(CourseMember, CourseMember.account_id == Account.id)
             .outerjoin(Report, (Report.task_id == Participation.task_id) & (Report.student_id == Account.id))
             .outerjoin(ReportVersion, (ReportVersion.report_id == Report.id) &
                        (ReportVersion.number == Report.active_number) & (Report.state == "graded"))
             .outerjoin(Review, (Review.version_id == ReportVersion.id) & Review.published_at.is_not(None))
             .outerjoin(QuizAttempt, (QuizAttempt.task_id == Participation.task_id) &
                        (QuizAttempt.student_id == Account.id))
             .where(Participation.task_id.in_(task_ids), *filters)
             .order_by(Participation.task_id, Account.personnel_id))

    meetings = defaultdict(list)
    for meeting in db.scalars(select(ClassMeeting).where(ClassMeeting.task_id.in_(task_ids))):
        meetings[meeting.task_id].append(meeting)
    quizzes = {quiz.task_id: quiz for quiz in db.scalars(select(Quiz).where(Quiz.task_id.in_(task_ids)))}
    checkins = {}
    if meetings:
        recorded = (select(Checkin).join(ClassMeeting)
                    .join(CourseMember, CourseMember.account_id == Checkin.student_id)
                    .where(ClassMeeting.task_id.in_(task_ids), *filters))
        checkins = {(item.meeting_id, item.student_id): item for item in db.scalars(recorded)}

    for assignment, student, left_at, report_state, score, attempt in db.execute(query):
        state = report_state or ("exempt" if assignment.exempt else "missing")
        quiz = quizzes.get(assignment.task_id)
        submitted = quiz is not None and attempt is not None and attempt.submitted_at is not None
        quiz_score = None
        if submitted:
            quiz_score = attempt.score if student_id is None else quiz_view(quiz, attempt, False)["score"]
        attendance = [
            {"label": meeting.label, "status": attendance_status(checkins.get((meeting.id, student.id)), meeting)}
            for meeting in meetings[assignment.task_id] if meeting.students is None or student.id in meeting.students
            or (meeting.id, student.id) in checkins
        ]
        by_task[assignment.task_id].append({
            "student": student.display_name, "personnel_id": student.personnel_id,
            "historical": left_at is not None, "exempt": assignment.exempt, "state": state, "score": score,
            "owed": report_owed(course, statuses[assignment.task_id], left_at, student.enabled,
                                assignment.exempt, report_state),
            "quiz_status": "未布置" if quiz is None else ("已交" if submitted else "未交"),
            "quiz_submitted": submitted, "quiz_score": quiz_score, "attendance": attendance,
        })
    return by_task


def progress_totals(rows):
    states = Counter()
    attendance = Counter()
    grades = []
    applicable = owed = 0
    for row in rows:
        states[row["state"]] += 1
        attendance.update(item["status"] for item in row["attendance"])
        if row["score"] is not None:
            grades.append(row["score"])
        if not row["exempt"]:
            applicable += 1
            owed += row["owed"]

    counts = {state: states[state] for state in
              ("missing", "draft", "submitted", "reviewing", "returned", "graded", "exempt")}
    counts.update(owed=owed, unverified=attendance["unverified"], applicable=applicable)
    return {
        "counts": counts, "grade_samples": len(grades),
        "average": sum(grades) / len(grades) if grades else None,
        "ungraded": states.total() - len(grades),
        "attendance_recorded": attendance.total() - attendance["unverified"] - attendance["pending"],
        "attendance_pending": attendance["pending"],
    }


def progress(db, actor, task_id, scope="all"):
    task, course, teacher, _, _ = task_scope(db, actor, task_id)
    rows = progress_rows(db, course, [task], scope, None if teacher else actor.id)[task.id]
    totals = progress_totals(rows)
    return {"course": course.name, "task": task.title, "scope": scope, "counts": totals["counts"],
            "grade_samples": totals["grade_samples"], "average": totals["average"], "rows": rows}


def course_progress_data(db, actor, course_id, scope):
    course, _, _ = course_scope(db, actor, course_id, teacher=True)
    tasks = list(db.execute(select(Task.id, Task.title, Task.status)
                            .where(Task.course_id == course_id, Task.status != "draft").order_by(Task.id)))
    rows = progress_rows(db, course, tasks, scope)
    member_count = db.scalar(select(func.count()).select_from(CourseMember)
                             .where(*member_filters(course_id, scope)))
    summary = {
        "course": course.name, "term": course.term, "scope": scope, "members": member_count,
        **progress_totals(chain.from_iterable(rows.values())),
        "tasks": [{"id": task.id, "title": task.title, "status": task.status,
                   **progress_totals(rows[task.id])} for task in tasks],
    }
    return summary, rows


def course_progress(db, actor, course_id, scope):
    summary, _ = course_progress_data(db, actor, course_id, scope)
    return summary


def spreadsheet_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def csv_bytes(rows):
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerows([spreadsheet_cell(value) for value in row] for row in rows)
    return output.getvalue().encode("utf-8-sig")


def download(body, media_type, filename, *, inline=False):
    disposition = "inline" if inline else "attachment"
    return Response(body, media_type=media_type, headers={
        "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(filename, safe='')}",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })


PROGRESS_HEADERS = ["姓名", "人员编号", "历史成员", "免交", "报告状态", "报告成绩",
                    "小测状态", "小测成绩", "课次考勤"]
SUMMARY_HEADERS = ["适用人次", "待交人次", "已公布成绩份数", "无已公布成绩人次", "均分",
                   "已记录考勤", "考勤待核实", "课次待结束"]
SCOPE_LABELS = {"all": "全部成员", "active": "在课成员", "historical": "历史成员"}


def progress_csv_row(row):
    return [row["student"], row["personnel_id"], "是" if row["historical"] else "否",
            "是" if row["exempt"] else "否", row["state"], row["score"],
            row["quiz_status"], row["quiz_score"],
            "，".join(f"{item['label']}：{item['status']}" for item in row["attendance"])]


def summary_csv_row(summary):
    counts = summary["counts"]
    average = summary["average"]
    return [counts["applicable"], counts["owed"], summary["grade_samples"], summary["ungraded"],
            "" if average is None else f"{average:.2f}", summary["attendance_recorded"],
            counts["unverified"], summary["attendance_pending"]]


def export_progress(db, actor, task_id, scope):
    task_scope(db, actor, task_id, teacher=True)
    report = progress(db, actor, task_id, scope)
    rows = [["课程", report["course"], "实验", report["task"], "范围", scope, "生成时间", timestamp(utc_now())],
            ["说明", "成绩为已公布有效成绩；考勤待核实与正式结果分开。"],
            PROGRESS_HEADERS]
    rows.extend(progress_csv_row(row) for row in report["rows"])
    return download(csv_bytes(rows), "text/csv", "教学进度.csv")


def export_course_progress(db, actor, course_id, scope):
    summary, details = course_progress_data(db, actor, course_id, scope)
    rows = [
        ["课程", summary["course"], "学期", summary["term"], "成员范围", SCOPE_LABELS[scope],
         "生成时间", timestamp(utc_now())],
        ["说明", "跨实验统计按学生与实验配对计数。均分只计当前有效且已公布的成绩，包含零分。空白表示无成绩。"],
        ["说明", "待交仅统计未归档课程中已发布实验的在课、启用、未免交且尚未正式提交的学生。考勤待核实与已记录结果分开，课次未结束时另列。"],
        ["课程汇总", "成员数", *SUMMARY_HEADERS],
        ["合计", summary["members"], *summary_csv_row(summary)],
        [],
        ["实验编号", "实验名称", "任务状态", *SUMMARY_HEADERS],
    ]
    for task in summary["tasks"]:
        state = "已撤销" if task["status"] == "withdrawn" else "已发布"
        rows.append([task["id"], task["title"], state, *summary_csv_row(task)])
    rows.extend([[], ["实验编号", "实验名称", *PROGRESS_HEADERS]])
    for task in summary["tasks"]:
        rows.extend([task["id"], task["title"], *progress_csv_row(row)] for row in details[task["id"]])
    return download(csv_bytes(rows), "text/csv", "课程汇总.csv")


def reading_source(db, actor, task_id=None, version_id=None):
    if version_id is not None:
        version, _, _, _ = version_scope(db, actor, version_id)
        record = version.snapshot["record"]
        fields = version.snapshot["definition"]["fields"]
    else:
        task, _, _, _ = student_task(db, actor, task_id)
        record = journal_data(db.get(Journal, (task.id, actor.id)))
        fields = task.definition["fields"]
    if record is None:
        fail("NO_RECORD", 404)
    return fields, record["rows"]


def export_readings(db, actor, task_id=None, version_id=None):
    fields, readings = reading_source(db, actor, task_id, version_id)
    rows = [[f"{field['label']} ({field['unit']})" if field["unit"] else field["label"] for field in fields] + ["备注"]]
    for row in readings:
        rows.append([row["values"].get(field["key"]) for field in fields] + [row["note"]])
    return download(csv_bytes(rows), "text/csv", "实验读数.csv")


def export_pdf(db, actor, version_id):
    version, _, _, _ = version_scope(db, actor, version_id)
    data = version.snapshot
    if data.get("pdf"):
        item = db.get(Material, data["pdf"]["id"])
        return download(item.content, item.mime, item.name)
    output = BytesIO()
    title = ParagraphStyle("ReportTitle", fontName=PDF_FONT, fontSize=18, leading=26, wordWrap="CJK")
    heading = ParagraphStyle("ReportHeading", fontName=PDF_FONT, fontSize=13, leading=20, wordWrap="CJK", spaceBefore=10)
    body = ParagraphStyle("ReportBody", fontName=PDF_FONT, fontSize=10, leading=16, wordWrap="CJK", alignment=TA_LEFT)

    def paragraph(value, style=body):
        return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)

    story = [paragraph(data["task_title"], title),
             paragraph(f"{data['student']} · {data['personnel_id']} · 版本 {version.number}"),
             paragraph(f"提交时间 {timestamp(version.submitted_at)}"), Spacer(1, 10)]
    for section in data["definition"]["sections"]:
        story.extend([paragraph(section["label"], heading), paragraph(data["sections"].get(section["key"], ""))])
    if data["record"] is not None:
        story.append(paragraph("实验原始读数", heading))
        fields = data["definition"]["fields"]
        for row in data["record"]["rows"]:
            readings = [f"{field['label']} {row['values'][field['key']]} {field['unit']}"
                        for field in fields if row["values"].get(field["key"]) is not None]
            story.append(paragraph(" · ".join([*readings, row["note"]])))
        story.append(paragraph(data["record"]["notes"]))
    for attachment in data["materials"]:
        item = db.get(Material, attachment["id"])
        picture = Image(BytesIO(item.content))
        scale = min(1, 410 / picture.imageWidth, 420 / picture.imageHeight)
        picture.drawWidth, picture.drawHeight = picture.imageWidth * scale, picture.imageHeight * scale
        story.extend([paragraph(item.name, heading), picture])
    SimpleDocTemplate(output, pagesize=A4, title=data["task_title"], author=data["student"]).build(story)
    return download(output.getvalue(), "application/pdf", f"实验报告-v{version.number}.pdf")
