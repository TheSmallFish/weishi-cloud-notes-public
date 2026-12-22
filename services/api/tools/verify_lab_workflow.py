"""Exercise the real local API and MySQL without resetting existing data."""

import csv
import json
import secrets
from datetime import datetime, timedelta, timezone
from io import BytesIO, StringIO
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from openpyxl import Workbook
from PIL import Image
from pypdf import PdfWriter
from reportlab.pdfgen import canvas
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.accounts.demo_config import demo_password
from app.accounts.models import Account, AccountChange
from app.courses.models import Course, CourseMember
from app.database import engine
from app.labs import models


HOST = "http://127.0.0.1:8000"
LAB = "/api/labs"
ADMIN = "/api/admin/accounts"


def call(path, token=None, method="GET", body=None, code=200, *, raw=False):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if isinstance(body, bytes):
        raw_body = body
        headers["Content-Type"] = "application/octet-stream"
    else:
        raw_body = json.dumps(body).encode() if body is not None else None
    request = Request(HOST + path, data=raw_body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=15) as response:
            actual = response.status
            result = response.read() if raw or actual == 204 else json.load(response)
    except HTTPError as error:
        actual, result = error.code, json.load(error)
    assert actual == code, (method, path, actual, code, result if isinstance(result, dict) else None)
    return result


def login(name, password):
    data = call("/api/auth/login", method="POST", body={"login_name": name, "password": password, "transport": "native"})
    assert not data["account"]["must_change_password"]
    return data["token"]


def stamp(**delta):
    return (datetime.now(timezone.utc) + timedelta(**delta)).isoformat()


def csv_file(rows):
    buffer = StringIO(newline="")
    csv.writer(buffer).writerows(rows)
    return buffer.getvalue().encode("utf-8-sig")


def spreadsheet(rows):
    book = Workbook()
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def picture():
    buffer = BytesIO()
    Image.new("RGB", (36, 24), color="#4E86BA").save(buffer, "PNG")
    return buffer.getvalue()


class Check:
    def __init__(self):
        self.prefix = "LABQA-" + secrets.token_hex(4) + "-"
        self.term = self.prefix + "TERM"
        self.templates = []
        self.batches = []
        self.tokens = []

    def session(self, name, password):
        token = login(name, password)
        self.tokens.append(token)
        return token

    def make_person(self, admin, suffix, role):
        name = self.prefix + suffix
        result = call(ADMIN, admin, "POST", {"personnel_id": name, "login_name": name, "display_name": name,
                      "roles": [role], "enabled": True, "reason": "系统联调一次性账号"}, code=201)
        return result["account"]["id"], self.session(name, result["initial_password"])

    def batch(self, admin, category, name, content):
        query = urlencode({"category": category, "term": self.term, "name": name})
        preview = call(LAB + "/imports?" + query, admin, "POST", content)
        self.batches.append(preview["id"])
        return preview

    def confirm(self, admin, batch, expected=200):
        return call(LAB + f"/imports/{batch['id']}/confirm", admin, "POST", code=expected)

    def setup(self):
        password = demo_password()
        if password is None:
            raise SystemExit("请在指定本机演示库运行联调，WEISHI_DEMO_PASSWORD 必须已配置。")
        admin = self.session("DEMO-ADMIN", password)
        teacher_id, teacher = self.make_person(admin, "TEACHER", "teacher")
        student_id, student = self.make_person(admin, "STUDENT", "student")
        outsider_id, outsider = self.make_person(admin, "OUTSIDER", "student")
        student2_id, student2 = self.make_person(admin, "STUDENT2", "student")
        account_name = self.prefix + "IMPORTED"
        account_number = account_name + '-ID'
        headers = ["personnel_id", "login_name", "display_name", "roles", "enabled"]
        assert '账号,姓名,角色,状态' in call(LAB + '/imports/template?category=people', admin, raw=True).decode('utf-8-sig')
        bad = self.batch(admin, "people", "invalid.csv", csv_file([headers, [account_name, "", "联调导入", "student", "true"]]))
        assert bad["counts"]["error"] == 1
        self.confirm(admin, bad, expected=422)
        assert "账号".encode() in call(LAB + f"/imports/{bad['id']}/errors.csv", admin, raw=True)
        first = self.batch(admin, "people", "people.csv", csv_file([headers, [account_number, account_name, "联调导入", "student", "true"]]))
        same_preview = self.batch(admin, "people", "people2.csv", csv_file([headers, [account_number, account_name, "联调导入", "student", "true"]]))
        assert self.confirm(admin, first)["status"] == "confirmed"
        assert self.confirm(admin, first)["id"] == first["id"]
        assert self.confirm(admin, same_preview, expected=409)["detail"]["code"] == "IMPORT_STALE"
        person_match = call(ADMIN + "?q=" + account_name, admin)
        assert len(person_match["accounts"]) == 1
        update_one = self.batch(admin, "people", "人员.csv", csv_file([
            ["账号", "姓名", "角色", "状态"], [account_name, "导入后修正", "学生", "启用"],
        ]))
        assert update_one["counts"]["change"] == 1
        self.confirm(admin, update_one)
        assert call(ADMIN + "?q=" + account_name, admin)["accounts"][0]["personnel_id"] == account_number
        history = call(LAB + "/imports?summary=true", admin)
        assert history["items"][0]["id"] == update_one["id"] and "rows" not in history["items"][0]
        assert call(LAB + f"/imports/{update_one['id']}", admin)["rows"][0]["input"]["login_name"] == account_name
        assert call("/api/auth/profile", student, "PUT", {"contact": "lab@example.invalid"})["contact"] == "lab@example.invalid"

        course_code = self.prefix + "IMPORT"
        teacher_number = self.prefix + "TEACHER"
        course_csv = csv_file([["课程编号", "课程名称", "教师账号", "课程说明", "加入方式"],
                               [course_code, "光学测量与数据处理", teacher_number, "联调光学实验", "开放选课"]])
        course_batch = self.batch(admin, "courses", "courses.csv", course_csv)
        assert self.confirm(admin, course_batch)["counts"]["new"] == 1
        teacher_batch = self.batch(admin, "teachers", "授课.csv", csv_file(
            [["course_code", "teacher_id"], [course_code, teacher_number]]))
        assert self.confirm(admin, teacher_batch)["counts"]["same"] == 1
        main_course = next(row for row in call("/api/courses?role=teacher", teacher)["mine"] if row["term"] == self.term)
        code_course = call("/api/courses", teacher, "POST", {
            "name": "数字电路实验", "term": self.term, "description": "联调电路实验",
            "join_mode": "code", "request_key": str(uuid4()),
        }, code=201)
        course_id = main_course["id"]
        page_url = "/api/courses/page?"
        def course_page(token, role, section, query):
            return call(page_url + urlencode(dict(role=role, section=section, q=query)), token)["items"]

        assert course_page(teacher, "teacher", "active", main_course["name"])[0]["id"] == course_id
        assert course_page(teacher, "teacher", "active", "%") == []
        assert not course_page(teacher, "teacher", "history", self.term)
        call(page_url + "role=teacher&section=enrol", teacher, code=403)
        call(page_url + "role=teacher&section=active", student, code=403)
        call(page_url + "role=student&section=active&page=0", student, code=422)
        dashboard = call(LAB + "/dashboard/teacher?preview_size=1", teacher)
        assert dashboard["course_count"] == 2 and len(dashboard["courses"]) == 1
        available = course_page(student, "student", "enrol", self.term)
        assert [row["id"] for row in available] == [course_id] and "join_code" not in available[0]
        call(f"/api/courses/{course_id}/join", student, "POST")
        assert not course_page(student, "student", "enrol", self.term)
        assert course_page(student, "student", "active", self.term)[0]["id"] == course_id
        call("/api/courses/join-code", student2, "POST", {"code": code_course["join_code"]})
        roster_workbook = spreadsheet([["课程编号", "学生账号", "是否在课"],
                                      [course_code, self.prefix + "STUDENT2", "是"]])
        roster = self.batch(admin, "roster", "roster.xlsx", roster_workbook)
        assert self.confirm(admin, roster)["counts"]["new"] == 1
        self_service_roster = self.batch(admin, "roster", "自主建课名册.xlsx", spreadsheet([
            ["course_code", "student_id", "active"], [str(code_course["id"]), self.prefix + "STUDENT", "true"],
        ]))
        assert self.confirm(admin, self_service_roster)["counts"]["new"] == 1
        overview = call(LAB + f"/courses/{course_id}", teacher)
        assert {row["id"] for row in overview["members"] if row["active"]} == {student_id, student2_id}
        call(LAB + f"/courses/{course_id}", outsider, code=403)
        call(LAB + f"/courses/{course_id}/announcement", teacher, "POST", {"text": "请带实验记录本"})
        assert any("实验记录本" in row["message"] for row in call(LAB + "/notices", student))

        definition = {
            "fields": [{"key": "distance", "label": "物距", "unit": "cm"}, {"key": "image", "label": "像距", "unit": "cm"}],
            "steps": ["校准光具座", "记录两组读数"],
            "sections": [{"key": "result", "label": "实验结论", "required": True}],
            "rubric": [{"key": "reasoning", "label": "结论与依据", "max_score": 20}],
            "require_record": True,
        }
        missing_fields = {"title": self.prefix + "缺少读数栏的实验", "detail": "",
                          "definition": {**definition, "fields": []}}
        assert call(LAB + "/templates", admin, "POST", missing_fields, code=422)["detail"]["code"] == "INVALID_INPUT"
        assert call(LAB + f"/courses/{course_id}/tasks", teacher, "POST", {
            **missing_fields, "due_at": stamp(days=1),
        }, code=422)["detail"]["code"] == "INVALID_INPUT"
        template = call(LAB + "/templates", admin, "POST", {
            "title": self.prefix + "焦距测量", "detail": "观察凸透镜成像并记录两种距离", "definition": definition,
        })
        self.templates.append(template["id"])
        drafts = call(LAB + "/templates/generate", teacher, "POST", {
            "template_id": template["id"], "course_ids": [course_id, code_course["id"]], "due_at": stamp(days=1),
        })
        assert len(drafts) == 2
        legacy = next(item for item in drafts if item["course_id"] == code_course["id"])
        with Session(engine()) as db, db.begin():
            db.get(models.Template, template["id"]).definition = missing_fields["definition"]
            db.get(models.Task, legacy["id"]).definition = missing_fields["definition"]
        assert call(LAB + "/templates/generate", teacher, "POST", {
            "template_id": template["id"], "course_ids": [course_id], "due_at": stamp(days=1),
        }, code=422)["detail"]["code"] == "INVALID_DEFINITION"
        assert call(LAB + f"/tasks/{legacy['id']}/publish", teacher, "POST", code=422)["detail"]["code"] == "INVALID_DEFINITION"
        assert call(LAB + f"/tasks/{legacy['id']}", teacher)["status"] == "draft"
        task_id = next(item["id"] for item in drafts if item["course_id"] == course_id)
        assert not call(LAB + f"/courses/{course_id}", student)["tasks"]
        call(LAB + f"/tasks/{task_id}/publish", teacher, "POST")
        assert call(LAB + f"/tasks/{task_id}", student)["definition"] == definition
        call(LAB + f"/tasks/{task_id}/schedule", teacher, "PUT", {
            "due_at": stamp(days=2), "detail": "补充提交说明", "reason": "本周实验室调整",
        })
        return admin, teacher, student, student2, outsider, student_id, student2_id, course_id, task_id

    def progress_regression(self, teacher, student, student_id, course_id, task_id):
        """Compare the task list, both progress APIs and both CSV files on the same records."""
        base = LAB + f"/courses/{course_id}"
        source = call(LAB + f"/tasks/{task_id}", teacher)
        body = {k: source[k] for k in ("title", "detail", "definition", "due_at")}
        target_id = call(base + "/tasks", teacher, "POST", body)["id"]
        path = LAB + f"/tasks/{target_id}"
        call(path + "/publish", teacher, "POST")

        def csv_rows(url):
            data = call(url + "/progress.csv", teacher, raw=True).decode("utf-8-sig")
            return list(csv.reader(StringIO(data)))

        def compare(owed, statuses):
            listing = next(t for t in call(base, teacher)["tasks"] if t["id"] == target_id)
            progress = call(path + "/progress", teacher)
            summary = call(base + "/progress", teacher)
            item = next(t for t in summary["tasks"] if t["id"] == target_id)
            exported = csv_rows(base)
            split = exported.index([], 6)
            task_row = next(r for r in exported[7:split] if r[0] == str(target_id))
            assert listing["owed"] == progress["counts"]["owed"] == item["counts"]["owed"] == int(task_row[4]) == owed
            assert int(exported[4][3]) == summary["counts"]["owed"] == sum(t["counts"]["owed"] for t in summary["tasks"])
            detailed = [r[2:] for r in exported[split + 2:] if r[0] == str(target_id)]
            assert detailed == csv_rows(path)[3:]
            assert sorted(r[6] for r in detailed) == sorted(r["quiz_status"] for r in progress["rows"]) == sorted(statuses)
            return detailed

        compare(2, ["未布置", "未布置"])
        quiz = {"opens_at": stamp(minutes=-5), "closes_at": stamp(minutes=5), "reveal": "after_close",
                "questions": [{"prompt": "长度单位", "options": ["cm", "kg"], "correct": 0,
                               "points": 4, "explanation": "cm 表示厘米"}]}
        call(path + "/quiz", teacher, "POST", quiz)
        call(path + "/quiz/answers", student, "PUT", {"answers": {"0": 1}})
        compare(2, ["未交", "未交"])
        call(path + "/quiz/submit", student, "POST", {"answers": {"0": 1}})
        mine = call(path + "/progress", student)["rows"][0]
        assert mine["quiz_submitted"] and mine["quiz_score"] is None
        scores = {r[6]: r[7] for r in compare(2, ["已交", "未交"])}
        assert scores["未交"] == "" and float(scores["已交"]) == 0, scores
        call(path + f"/participants/{student_id}", teacher, "PUT", {"reason": "免交报告", "exempt": True})
        compare(1, ["已交", "未交"])
        call(path + "/withdraw", teacher, "POST", {"reason": "撤销重复实验"})
        compare(0, ["已交", "未交"])
        print("Progress: owed 2/1/0, quiz absent/draft/submitted, hidden and zero scores, CSV agreement passed.")

    def join_confirmation(self, teacher, student, original_task):
        root = LAB + f"/tasks/{original_task}"
        slot = {"label": "选课冲突核对", "place": "实验楼", "starts_at": stamp(hours=1),
                "opens_at": stamp(minutes=50), "closes_at": stamp(hours=2)}
        enrolled = call("/api/courses", teacher, "POST", {
            "name": self.prefix + "已选课程", "term": self.term, "description": "", "join_mode": "open",
            "request_key": str(uuid4()),
        }, code=201)
        call(f"/api/courses/{enrolled['id']}/join", student, "POST")
        existing_task = call(LAB + f"/courses/{enrolled['id']}/tasks", teacher, "POST", {
            "title": "已选实验", "detail": "", "definition": call(root, teacher)["definition"], "due_at": stamp(days=2),
        })
        existing_path = LAB + f"/tasks/{existing_task['id']}"
        call(existing_path + "/publish", teacher, "POST")
        existing_meeting = call(existing_path + "/meetings", teacher, "POST", slot)
        target = call("/api/courses", teacher, "POST", {
            "name": self.prefix + "选课确认", "term": self.term, "description": "", "join_mode": "open",
            "request_key": str(uuid4()),
        }, code=201)
        task = call(LAB + f"/courses/{target['id']}/tasks", teacher, "POST", {
            "title": "待选实验", "detail": "", "definition": call(root, teacher)["definition"], "due_at": stamp(days=2),
        })
        lab_path = LAB + f"/tasks/{task['id']}"
        call(lab_path + "/publish", teacher, "POST")
        meeting = call(lab_path + "/meetings", teacher, "POST", slot)
        route = f"/api/courses/{target['id']}/join"
        preview = call(route + "/preview", student, "POST")
        assert preview["course"]["name"] == target["name"] and preview["conflict_count"] == 1
        call(route + "/preview", teacher, "POST", code=403)
        assert not any(row["id"] == target["id"] for row in call("/api/courses?role=student", student)["mine"])
        assert call(route, student, "POST", code=409)["detail"]["code"] == "COURSE_SCHEDULE_CHANGED"
        call(lab_path + f"/meetings/{meeting['id']}", teacher, "PUT", {
            **slot, "starts_at": stamp(minutes=80), "reason": "调整实验课次",
        })
        call(existing_path + f"/meetings/{existing_meeting['id']}", teacher, "PUT", {
            **slot, "starts_at": stamp(minutes=-10), "opens_at": stamp(minutes=-20),
            "reason": "核对正在进行的课次",
        })
        stale = route + "?" + urlencode({"conflict_key": preview["conflict_key"]})
        assert call(stale, student, "POST", code=409)["detail"]["code"] == "COURSE_SCHEDULE_CHANGED"
        refreshed = call(route + "/preview", student, "POST")
        assert refreshed["conflict_count"] == 1 and refreshed["conflict_key"] != preview["conflict_key"]
        assert call(route + "?" + urlencode({"conflict_key": refreshed["conflict_key"]}), student, "POST")["joined"]
        assert call(route, student, "POST")["joined"]

        private_course = call("/api/courses", teacher, "POST", {
            "name": self.prefix + "课程码确认", "term": self.term, "description": "", "join_mode": "code",
            "request_key": str(uuid4()),
        }, code=201)
        body = {"code": private_course["join_code"]}
        code_view = call("/api/courses/join-code/preview", student, "POST", body)
        assert code_view["course"]["id"] == private_course["id"] and code_view["scheduled_count"] == 0
        assert "join_code" not in code_view["course"]
        assert call("/api/courses/join-code", student, "POST", body)["joined"]
        print("Open and code enrolment preview, stale conflicts and retry passed.")

    def targeted_review(self, teacher, student, student2, student_id, student2_id, course_id, original_task):
        base = LAB + f"/courses/{course_id}"
        definition = call(LAB + f"/tasks/{original_task}", teacher)["definition"]
        due = stamp(days=1)
        task = call(base + "/tasks", teacher, "POST", {
            "title": "光具座分组复测", "detail": "", "definition": definition,
            "due_at": due, "students": [student_id],
        })
        root = LAB + f"/tasks/{task['id']}"
        call(root + "/publish", teacher, "POST")
        assert call(root, teacher)["participants"] == [student_id]
        call(root, student2, code=403)
        deadline = stamp(days=2)
        added = call(root + f"/participants/{student2_id}", teacher, "PUT", {
            "extension_at": deadline, "reason": "加入补测小组",
        })
        assert added["added"]
        assert call(root, student2)["effective_due"] == added["extension_at"]
        assert call(root, student)["effective_due"] != added["extension_at"]
        assert call(root, teacher)["participant_settings"][str(student2_id)]["extension_at"] == added["extension_at"]
        assert any("实验已补派" in row["message"] for row in call(LAB + "/notices", student2))
        saved = call(root + f"/participants/{student2_id}", teacher, "PUT", {"reason": "恢复常规截止"})
        assert not saved["added"] and saved["extension_at"] is None
        assert call(root, student2)["effective_due"] == call(root, student)["effective_due"]

        for index, participant in enumerate((student_id, student2_id), start=1):
            call(root + "/meetings", teacher, "POST", {
                "label": f"分组课次 {index}", "place": f"实验室 {index}", "students": [participant],
                "starts_at": stamp(hours=index), "opens_at": stamp(minutes=1), "closes_at": stamp(hours=4),
            })
        for actor, place in ((teacher, "实验室 1"), (student, "实验室 1"), (student2, "实验室 2")):
            course_task = next(item for item in call(base, actor)["tasks"] if item["id"] == task["id"])
            assert course_task["next_meeting"]["place"] == place

        bank = LAB + "/quiz-bank"
        headers = next(csv.reader(StringIO(call(bank + "/template.csv", teacher, raw=True).decode("utf-8-sig"))))
        def question_row(prompt, answer, points):
            row = {"题干": prompt, "选项A": "校准", "选项B": "读数", "正确选项": answer, "分值": points, "解析": "先校准仪器"}
            return [row.get(header, "") for header in headers]
        questions = [headers, question_row("实验第一步是什么？", "A", 2), question_row("校准后做什么？", "b", 1.5)]
        csv_path = bank + "/import?name=quiz.csv"
        workbook_path = bank + "/import?name=quiz.xlsx&target=bank"
        assert call(csv_path, teacher, "POST", csv_file(questions))["questions"][1]["correct"] == 1
        assert len(call(workbook_path, teacher, "POST", spreadsheet(questions))["questions"]) == 2
        assert call(workbook_path, teacher, "POST", spreadsheet(questions))["questions"] == []
        bad = call(csv_path, teacher, "POST", csv_file([*questions, question_row("错误行", "H", 1)]), code=422)
        assert bad["detail"]["rows"][0]["row"] == 4
        call(csv_path, student, "POST", csv_file(questions), code=403)
        quiz_xlsx = bank + "/import?name=quiz.xlsx"
        wide = [*questions, [*questions[1], *([None] * 8), "多余内容"]]
        for path, data in ((csv_path, csv_file(wide)), (quiz_xlsx, spreadsheet(wide))):
            issue = call(path, teacher, "POST", data, code=422)["detail"]["rows"][0]
            assert issue["row"] == 4 and f"第 {len(wide[-1])} 列" in issue["problems"][0]
        blank_columns = [headers, [*questions[1], None, None]]
        assert len(call(quiz_xlsx, teacher, "POST", spreadsheet(blank_columns))["questions"]) == 1
        extra_header = spreadsheet([[*headers, "多余列名"], questions[1]])
        issue = call(quiz_xlsx, teacher, "POST", extra_header, code=422)["detail"]
        assert issue["code"] == "IMPORT_HEADERS" and issue["column"] == len(headers) + 1

        report = root + "/report"
        file_path = root + "/materials?name=original.pdf&kind=report"
        call(file_path, student, "POST", picture(), code=422)
        document = BytesIO()
        writer = canvas.Canvas(document)
        writer.drawString(64, 720, "Optics lab report from the student")
        writer.save()
        pdf = document.getvalue()
        assert call(file_path, student, "POST", pdf[:60], code=422)["detail"]["code"] == "PDF_INVALID"
        alternate = PdfWriter()
        alternate.add_blank_page(width=200, height=200)
        alternate_pdf = BytesIO()
        alternate.write(alternate_pdf)
        assert call(file_path, student, "POST", alternate_pdf.getvalue())["mime"] == "application/pdf"
        alternate.encrypt("test-password")
        protected = BytesIO()
        alternate.write(protected)
        assert call(file_path, student, "POST", protected.getvalue(), code=422)["detail"]["code"] == "PDF_ENCRYPTED"
        material = call(file_path, student, "POST", pdf)
        attachment = LAB + f"/materials/{material['id']}"
        call(attachment, teacher, code=403)
        call(report, student2, "PUT", {"revision": 0, "mode": "pdf", "pdf_id": material["id"], "sections": {}}, code=422)
        draft = call(report, student, "PUT", {"revision": 0, "mode": "pdf", "pdf_id": material["id"], "sections": {}})
        assert draft["mode"] == "pdf" and not draft["sections"]
        assert call(attachment, student, "DELETE", code=409)["detail"]["code"] == "PDF_IN_DRAFT"
        assert call(report + "/preview", student)["missing"] == ["实验读数"]
        call(root + "/journal", student, "PUT", {
            "revision": 0, "rows": [{"values": {"distance": 24, "image": 36}}], "steps": [0],
        })
        preview = call(report + "/preview", student)
        assert not preview["missing"] and preview["snapshot"]["pdf"]["id"] == material["id"]
        receipt = call(report + "/submit", student, "POST", {
            "draft_revision": preview["draft_revision"], "journal_revision": preview["journal_revision"],
            "request_key": str(uuid4()),
        })
        version = LAB + f"/versions/{receipt['id']}"
        assert call(version, teacher)["snapshot"]["pdf"]["name"] == "original.pdf"
        assert call(version + "/report.pdf", teacher, raw=True) == pdf
        course_task = next(item for item in call(base, teacher)["tasks"] if item["id"] == task["id"])
        assert course_task["pending"] == 1 and course_task["owed"] == 1
        call(version + "/report.pdf", student2, code=403)
        assert call(attachment, student, "DELETE", code=409)["detail"]["code"] == "PDF_IN_VERSION"

        # Legacy drafts may refer to a file saved before structural PDF validation was introduced.
        with Session(engine()) as db, db.begin():
            legacy = models.Material(task_id=task["id"], author_id=student_id, name="legacy.pdf",
                                     mime="application/pdf", kind="report", content=pdf[:60],
                                     created_at=datetime.now(timezone.utc).replace(tzinfo=None))
            db.add(legacy)
            db.flush()
            legacy_id = legacy.id
        call(report, student, "PUT", {"revision": draft["revision"], "mode": "pdf", "pdf_id": legacy_id, "sections": {}})
        rejection = call(report + "/preview", student, code=422)
        assert rejection["detail"]["code"] == "PDF_INVALID"
        assert call(version + "/report.pdf", teacher, raw=True) == pdf
        print("Targeted assignment, grouped scheduling, CSV/XLSX columns and PDF validation passed.")

    def approval_corrections(self, teacher, student, student2, student_id, student2_id, course_id, task_id):
        course = LAB + f"/courses/{course_id}"
        definition = call(LAB + f"/tasks/{task_id}", teacher)["definition"]
        task = call(course + "/tasks", teacher, "POST", {
            "title": "补做更正联调", "detail": "核对审批更正和原有考勤", "definition": definition, "due_at": stamp(days=2),
        })
        target = LAB + f"/tasks/{task['id']}"
        call(target + "/publish", teacher, "POST")
        time_slot = {"kind": "makeup", "place": "教学实验室", "students": [],
                     "starts_at": stamp(minutes=15), "opens_at": stamp(minutes=-5), "closes_at": stamp(minutes=50)}
        old = call(target + "/meetings", teacher, "POST", {**time_slot, "label": "补做甲组"})
        new = call(target + "/meetings", teacher, "POST", {**time_slot, "label": "补做乙组"})

        participant = target + f"/participants/{student_id}"
        original = call(participant, teacher, "PUT", {
            "extension_at": stamp(days=3), "reason": "原个人延期",
        })["extension_at"]
        request = call(course + "/requests", student, "POST", {
            "kind": "makeup", "task_id": task["id"], "reason": "申请补做",
        })
        decision = course + f"/requests/{request['id']}"
        call(decision, teacher, "PUT", {
            "approved": True, "decision": "批准甲组", "makeup_id": old["id"], "extension_at": stamp(days=4),
        })
        assert old["id"] in {meeting["id"] for meeting in call(target, student)["meetings"]}
        call(decision, teacher, "PUT", {
            "approved": True, "decision": "改为乙组", "makeup_id": new["id"], "extension_at": stamp(days=5),
        })
        assigned = call(target, student)
        assert {meeting["id"] for meeting in assigned["meetings"]} == {new["id"]}
        assert assigned["effective_due"] != original
        checkin = target + f"/meetings/{new['id']}/checkin"
        receipt = call(checkin, student, "POST", {"code": new["code"]})
        call(decision, teacher, "PUT", {"approved": False, "decision": "撤销补做安排，保留已有考勤"})
        corrected = call(target, student)
        assert corrected["effective_due"] == original
        assert [(row["id"], row["attendance"], row["historical"]) for row in corrected["meetings"]] == [
            (new["id"], "present", True),
        ]
        assert call(checkin, student, "POST", {"code": new["code"]}) == receipt
        changed_group = next(row for row in call(target, teacher)["meetings"] if row["id"] == new["id"])
        assert student_id not in changed_group["students"]

        withdrawal = call(course + "/requests", student2, "POST", {"kind": "withdrawal", "reason": "申请退课"})
        decision = course + f"/requests/{withdrawal['id']}"
        call(decision, teacher, "PUT", {"approved": True, "decision": "批准退课"})
        assert not next(row for row in call(course, teacher)["members"] if row["id"] == student2_id)["active"]
        call(decision, teacher, "PUT", {"approved": False, "decision": "更正为继续在课"})
        assert next(row for row in call(course, teacher)["members"] if row["id"] == student2_id)["active"]
        print("Makeup rescheduling, previous deadline, recorded attendance and withdrawal correction passed.")

    def session_actions(self, teacher, student, student2, outsider, student2_id, course_id, task_id):
        root = LAB + f"/tasks/{task_id}"
        slots = {"label": "第一场", "place": "实验楼 B201", "starts_at": stamp(minutes=10),
                 "opens_at": stamp(minutes=-5), "closes_at": stamp(minutes=10)}
        day = call(root + "/meetings", teacher, "POST", slots)
        revised = call(root + f"/meetings/{day['id']}", teacher, "PUT", {**slots, "place": "实验楼 B202", "reason": "实验室调度"})
        checkin = root + f"/meetings/{day['id']}/checkin"
        call(checkin, student, "POST", {"code": "NOTVALID"}, code=409)
        call(checkin, student, "POST", {"code": "无效签到码"}, code=409)
        call(root + f"/participants/{student2_id}", teacher, "PUT", {"exempt": True, "reason": "免交报告，照常参加实验"})
        assert call(checkin, student2, "POST", {"code": revised["code"]})["status"] == "present"
        assert call(root + "/journal", student2, "PUT", {
            "revision": 0, "rows": [{"values": {"distance": 24}, "note": ""}], "steps": [], "notes": "",
        })["revision"] == 1
        assert call(root + "/report", student2, "PUT", {
            "revision": 0, "sections": {"result": "无需提交"}, "file_ids": [],
        }, code=409)["detail"]["code"] == "PARTICIPATION_CLOSED"
        arrived = call(checkin, student, "POST", {"code": revised["code"]})
        assert call(checkin, student, "POST", {"code": revised["code"]}) == arrived
        assert call(root + f"/meetings/{day['id']}", teacher, "PUT", {
            **slots, "place": "实验楼 B303", "students": [student2_id], "reason": "调整学生分组",
        }, code=409)["detail"]["code"] == "ATTENDANCE_ROSTER_LOCKED"
        saved_meeting = call(root, student)["meetings"][0]
        assert saved_meeting["id"] == day["id"] and saved_meeting["attendance"] == "present"
        assert saved_meeting["place"] == revised["place"]
        assert call(checkin, student, "POST", {"code": revised["code"]}) == arrived
        request_base = LAB + f"/courses/{course_id}/requests"
        request = {"task_id": task_id, "meeting_id": day["id"], "kind": "leave", "reason": "课前请假"}
        proof = picture()
        material = call(root + "/materials?name=proof.png&kind=request", student2, "POST", proof)
        proof_route = LAB + f"/materials/{material['id']}"
        request["evidence_id"] = material["id"]
        assert call(proof_route, student2, raw=True) == proof
        call(proof_route, teacher, code=403)
        assert call(request_base, student, "POST", request, code=422)["detail"]["code"] == "INVALID_MATERIALS"
        leave = call(request_base, student2, "POST", request)
        assert call(request_base, student2, "POST", request)["id"] == leave["id"]
        assert call(proof_route, teacher, raw=True) == proof
        call(proof_route, student, code=403)
        call(proof_route, outsider, code=403)
        assert call(LAB + f"/courses/{course_id}", teacher)["requests"][0]["evidence_id"] == material["id"]
        decision_route = request_base + f"/{leave['id']}"
        call(decision_route, teacher, "PUT", {"approved": True, "decision": "已核对"})
        assert call(root, student2)["meetings"][0]["attendance"] == "excused"
        correction = {"approved": False, "decision": "重新核对考勤记录"}
        assert call(decision_route, teacher, "PUT", correction, code=422)["detail"]["code"] == "ATTENDANCE_REVIEW_REQUIRED"
        call(decision_route, teacher, "PUT", {**correction, "attendance_status": "absent"})
        assert call(root, student2)["meetings"][0]["attendance"] == "absent"
        makeup = call(root + "/meetings", teacher, "POST", {**slots, "label": "补做场", "kind": "makeup", "students": []})
        makeup_request = {"task_id": task_id, "kind": "makeup", "reason": "补录实验"}
        call(request_base, student2, "POST", {**makeup_request, "meeting_id": makeup["id"]}, code=422)
        request = call(request_base, student2, "POST", makeup_request)
        call(request_base + f"/{request['id']}", teacher, "PUT", {
            "approved": True, "decision": "安排补做", "makeup_id": makeup["id"], "extension_at": stamp(days=3),
        })
        assert len(call(root, student2)["meetings"]) == 2
        call(root + f"/meetings/{day['id']}/attendance/{student2_id}", teacher, "PUT",
             {"status": "late", "reason": "核对纸质签到"})
        quiz = {"opens_at": stamp(minutes=-5), "closes_at": stamp(minutes=5), "reveal": "after_submit",
                "questions": [{"prompt": "长度采用何单位", "options": ["cm", "kg"], "correct": 0,
                               "points": 4, "explanation": "cm 是长度单位"}]}
        bank = LAB + "/quiz-bank"
        original = quiz["questions"][0]
        saved_question = call(bank, teacher, "POST", original)
        bank_item = bank + f"/{saved_question['id']}"
        assert call(bank, teacher)[0]["question"] == original
        call(bank, student, code=403)
        call(bank_item, student, "PUT", original, code=403)
        call(root + "/quiz", teacher, "POST", {**quiz, "questions": [saved_question["question"]]})
        changed = {**original, "points": 6, "correct": 1, "explanation": "新版本解析"}
        assert call(bank_item, teacher, "PUT", changed)["question"] == changed
        assert call(root, teacher)["quiz"]["questions"] == [original]
        assert "correct" not in call(root, student)["quiz"]["questions"][0]
        call(root + "/quiz/answers", student, "PUT", {"answers": {"0": 0}})
        answer = call(root + "/quiz/submit", student, "POST", {"answers": {"0": 0}})
        assert answer["score"] == 4
        assert call(root + "/quiz/submit", student2, "POST", {"answers": {"0": 1}})["score"] == 0
        assert call(root + "/quiz/submit", student, "POST", {"answers": {"0": 1}})["score"] == 4
        assert len(call(root, student)["history"]) >= 3
        print("Course, CSV/XLSX import, templates, attendance, private evidence, requests, quiz bank snapshot and notices passed.")
        return checkin, revised["code"], arrived, root + "/quiz/submit", answer["submitted_at"]

    def report_actions(self, teacher, student, student2, outsider, course_id, task_id):
        root = LAB + f"/tasks/{task_id}"
        req = {"revision": 0, "rows": [{"values": {"distance": 22, "image": 19}, "note": "第一组"},
                                        {"values": {"distance": 27, "image": 17}, "note": "第二组"}], "steps": [0], "notes": "测光"}
        journal = call(root + "/journal", student, "PUT", req)
        assert journal["revision"] == 1
        assert call(root + "/journal", student, "PUT", req, code=409)["detail"]["server"]["revision"] == 1
        material_path = root + "/materials?name=photo.png&kind=journal"
        call(material_path, student, "POST", b"wrong", code=422)
        photo = call(material_path, student, "POST", picture())
        photo_route = LAB + f"/materials/{photo['id']}"
        call(photo_route, teacher, code=403)
        call(photo_route, outsider, code=403)

        def submit(text, revision):
            call(root + "/report", student, "PUT", {"revision": revision, "sections": {"result": text}, "file_ids": [photo["id"]]})
            preview = call(root + "/report/preview", student)
            request = {"draft_revision": preview["draft_revision"], "journal_revision": preview["journal_revision"], "request_key": str(uuid4())}
            return request, call(root + "/report/submit", student, "POST", request)

        payload, v1 = submit("记录初始观察结果。", 0)
        assert call(root + "/report/submit", student, "POST", payload) == v1
        _, v2 = submit("对两组测量进行了初步比较。", 1)
        version = LAB + f"/versions/{v2['id']}"
        call(LAB + f"/versions/{v1['id']}/review", teacher, "POST", code=409)
        call(version + "/review", teacher, "POST")
        locked = call(root + "/report", student, "PUT", {
            "revision": 2, "sections": {"result": "批阅中不可保存"},
        }, code=409)
        assert locked["detail"]["code"] == "REPORT_LOCKED"
        stale = call(root + "/report/preview", student)
        call(root + "/report/submit", student, "POST", {"draft_revision": stale["draft_revision"],
              "journal_revision": stale["journal_revision"], "request_key": str(uuid4())}, code=409)
        review = {"marks": {"reasoning": 0}, "feedback": "先写明误差来源。", "publish": False, "request_key": str(uuid4())}
        call(version + "/review", teacher, "PUT", review)
        assert call(version, student)["review"] is None
        call(version + "/return", teacher, "POST", {"note": "补充误差分析", "due_at": stamp(days=1)})
        task_detail = call(root, student)
        due = task_detail["report"]["return_due"]
        task_row = next(item for item in call(LAB + f"/courses/{course_id}", student)["tasks"] if item["id"] == task_id)
        action = next(item for item in call(LAB + "/dashboard/student", student)["actions"] if item["task_id"] == task_id)
        assert task_detail["effective_due"] == task_row["effective_due"] == action["at"] == due
        assert due != task_row["due_at"]
        teacher_task = next(item for item in call(LAB + f"/courses/{course_id}", teacher)["tasks"] if item["id"] == task_id)
        assert teacher_task["pending"] == 0 and teacher_task["returned"] == 1 and teacher_task["return_overdue"] == 0
        with Session(engine()) as db, db.begin():
            report_id = db.get(models.ReportVersion, v2["id"]).report_id
            report = db.get(models.Report, report_id)
            prior_due = report.return_due
            report.return_due = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
        late_action = next(item for item in call(LAB + "/dashboard/teacher", teacher)["actions"]
                           if item["task_id"] == task_id)
        assert (late_action["kind"], late_action["tab"], late_action["review_filter"], late_action["count"]) == (
            "overdue-return", "review", "overdue-return", 1,
        )
        assert call(root, teacher)["reports"][0]["return_overdue"]
        with Session(engine()) as db, db.begin():
            db.get(models.Report, report_id).return_due = prior_due
        _, v3 = submit("多次测量降低了偶然误差。", 2)
        current = LAB + f"/versions/{v3['id']}"
        call(current + "/review", teacher, "POST")
        call(current + "/review", teacher, "PUT", {**review, "marks": {"reasoning": 100},
                                                   "publish": True, "request_key": str(uuid4())}, code=422)
        publish = {**review, "publish": True, "request_key": str(uuid4())}
        grade = call(current + "/review", teacher, "PUT", publish)
        assert grade["score"] == 0 and call(current, student)["review"]["score"] == 0
        locked = call(root + "/report", student, "PUT", {
            "revision": 3, "sections": {"result": "成绩公布后不可保存"},
        }, code=409)
        assert locked["detail"]["code"] == "REPORT_LOCKED"
        locked_pdf = call(root + "/materials?name=locked.pdf&kind=report", student, "POST", b"PDF", code=409)
        assert locked_pdf["detail"]["code"] == "REPORT_LOCKED"
        progress = call(root + "/progress", teacher)
        assert progress["grade_samples"] == 1 and progress["average"] == 0
        course_progress = LAB + f"/courses/{course_id}/progress"
        course_totals = call(course_progress, teacher)
        assert course_totals["grade_samples"] == 1 and course_totals["average"] == 0
        assert next(t for t in course_totals["tasks"] if t["id"] == task_id)["counts"] == progress["counts"]
        call(course_progress + ".csv", student, code=403)
        assert len(call(root + "/progress", student2)["rows"]) == 1
        call(root + "/progress.csv", student, code=403)
        assert "报告成绩".encode() in call(root + "/progress.csv", teacher, raw=True)
        corrected = call(current + "/review", teacher, "PUT", {**review, "publish": True, "marks": {"reasoning": 19},
                         "reason": "复核分项依据", "request_key": str(uuid4())})
        assert corrected["score"] == 19
        assert call(current + "/review", teacher, "PUT", publish)["score"] == 0
        assert call(current, student)["review"]["score"] == 19
        assert call(photo_route + f"?version_id={v3['id']}", teacher, raw=True) == picture()
        call(current, student2, code=403)
        assert call(current + "/report.pdf", student, raw=True).startswith(b"%PDF-")
        assert b"22.0" in call(current + "/readings.csv", teacher, raw=True)
        chart = call(current + "/chart.svg?x=distance&y=image&shape=line", teacher, raw=True)
        assert b"<svg" in chart and b"<polyline" in chart
        message = {"message": "我已核对报告中的第二组数值。", "request_key": str(uuid4())}
        first = call(current + "/discussion", teacher, "POST", message)
        assert call(current + "/discussion", teacher, "POST", message)["id"] == first["id"]
        notice = next(item for item in call(LAB + "/notices", student) if item["version_id"] == v3["id"] and "新回复" in item["message"])
        assert call(LAB + f"/notices/{notice['id']}", student, "PUT")["read"]
        assert len(call(current, student)["history"]) == 3

        base = LAB + f"/courses/{course_id}"
        leaving = call(base + "/requests", student2, "POST", {"kind": "withdrawal", "reason": "联调历史成员"})
        call(base + f"/requests/{leaving['id']}", teacher, "PUT", {"approved": True, "decision": "批准退出"})
        assert len(call(root + "/progress?scope=historical", teacher)["rows"]) == 1
        prior = call(course_progress + "?scope=historical", teacher)
        assert prior["counts"]["applicable"] > 0 and prior["counts"]["owed"] == 0
        call(base + "/archive", teacher, "POST", {"reason": "本学期教学结束"})
        assert call(base, student)["archived"] and call(current + "/report.pdf", student, raw=True).startswith(b"%PDF-")
        current_totals = call(course_progress + "?scope=active", teacher)
        historical = call(course_progress + "?scope=historical", teacher)
        assert current_totals["grade_samples"] == 1 and current_totals["average"] == 19
        assert current_totals["counts"]["owed"] == historical["counts"]["owed"] == 0
        assert all(t["owed"] == 0 for t in call(base, teacher)["tasks"])
        assert historical["members"] == 1 and historical["grade_samples"] == 0 and historical["average"] is None
        summary_csv = call(course_progress + ".csv?scope=historical", teacher, raw=True).decode("utf-8-sig")
        rows = list(csv.reader(StringIO(summary_csv)))
        assert rows[4][1:7] == [
            "1", str(historical["counts"]["applicable"]), str(historical["counts"]["owed"]),
            "0", str(historical["ungraded"]), "",
        ]
        assert rows[-1][4] == "是" and rows[-1][7] == ""

        call(root + "/journal", student, "PUT", {"revision": 1, "rows": [], "steps": []}, code=409)
        print("Journal, attachments, conflict, report revisions, grading, CSV/PDF, discussion and archive passed.")

    def cleanup(self):
        with Session(engine()) as db, db.begin():
            courses = list(db.scalars(select(Course.id).where(Course.term == self.term)))
            tasks = list(db.scalars(select(models.Task.id).where(models.Task.course_id.in_(courses))))
            meetings = list(db.scalars(select(models.ClassMeeting.id).where(models.ClassMeeting.task_id.in_(tasks))))
            reports = list(db.scalars(select(models.Report.id).where(models.Report.task_id.in_(tasks))))
            versions = list(db.scalars(select(models.ReportVersion.id).where(models.ReportVersion.report_id.in_(reports))))
            for model, condition in (
                (models.Notice, models.Notice.course_id.in_(courses)),
                (models.TeachingEvent, models.TeachingEvent.course_id.in_(courses)),
                (models.Discussion, models.Discussion.version_id.in_(versions)),
                (models.Review, models.Review.version_id.in_(versions)),
                (models.ReportVersion, models.ReportVersion.id.in_(versions)),
                (models.Report, models.Report.id.in_(reports)),
                (models.Material, models.Material.task_id.in_(tasks)),
                (models.Journal, models.Journal.task_id.in_(tasks)),
                (models.QuizAttempt, models.QuizAttempt.task_id.in_(tasks)),
                (models.Quiz, models.Quiz.task_id.in_(tasks)),
                (models.StudentRequest, models.StudentRequest.course_id.in_(courses)),
                (models.Checkin, models.Checkin.meeting_id.in_(meetings)),
                (models.ClassMeeting, models.ClassMeeting.id.in_(meetings)),
                (models.Participation, models.Participation.task_id.in_(tasks)),
                (models.Task, models.Task.id.in_(tasks)),
                (CourseMember, CourseMember.course_id.in_(courses)),
                (Course, Course.id.in_(courses)),
                (models.Template, models.Template.id.in_(self.templates) |
                 models.Template.title.startswith(self.prefix, autoescape=True)),
                (models.ImportBatch, models.ImportBatch.id.in_(self.batches)),
            ):
                db.execute(delete(model).where(condition))
            accounts = list(db.scalars(select(Account.id).where(Account.login_name.startswith(self.prefix, autoescape=True))))
            db.execute(delete(models.QuizBankQuestion).where(models.QuizBankQuestion.teacher_id.in_(accounts)))
            db.execute(delete(AccountChange).where(AccountChange.account_id.in_(accounts)))
            db.execute(delete(Account).where(Account.id.in_(accounts)))
        print("The run's temporary records were removed.")

    def run(self):
        if demo_password() is None:
            raise SystemExit("联调仅使用指定的本机独立演示库。")
        try:
            _, teacher, student, student2, outsider, student_id, student2_id, course_id, task_id = self.setup()
            self.progress_regression(teacher, student, student_id, course_id, task_id)
            self.approval_corrections(teacher, student, student2, student_id, student2_id, course_id, task_id)
            self.join_confirmation(teacher, student, task_id)
            self.targeted_review(teacher, student, student2, student_id, student2_id, course_id, task_id)
            checkin, code, receipt, quiz, submitted_at = self.session_actions(
                teacher, student, student2, outsider, student2_id, course_id, task_id,
            )
            self.report_actions(teacher, student, student2, outsider, course_id, task_id)
            assert call(checkin, student, "POST", {"code": code}) == receipt
            assert call(quiz, student, "POST", {"answers": {"0": 1}})["submitted_at"] == submitted_at
            print("Original attendance and quiz receipts remain available after archiving.")
        finally:
            try:
                for token in self.tokens:
                    call("/api/auth/logout", token, "POST", code=204)
            finally:
                self.cleanup()


if __name__ == "__main__":
    Check().run()
