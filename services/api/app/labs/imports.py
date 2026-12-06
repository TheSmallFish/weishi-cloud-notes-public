import csv
import hashlib
import json
from contextlib import closing
from io import BytesIO, StringIO
from pathlib import PurePath
from re import split
from uuid import uuid4
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from pydantic import ValidationError
from sqlalchemy import func, select

from ..accounts.management import create_account, prepare_account_password, require_administrator, update_account
from ..accounts.management_schemas import AccountChanges, ManagedAccount, NewAccount
from ..accounts.models import Account, Role
from ..accounts.router import read_session, require_token
from ..courses.models import Course, CourseMember
from ..courses.service import generate_join_code
from ..courses.schemas import NewCourse
from ..settings import IMPORT_FILE_BYTES, IMPORT_ROWS
from .access import utc_now, fail, has_role, require_role, timestamp
from .events import event, set_membership
from .models import ImportBatch


FIELDS = {
    "people": ("personnel_id", "login_name", "display_name", "roles", "enabled"),
    "courses": ("course_code", "name", "teacher_id", "description", "join_mode"),
    "teachers": ("course_code", "teacher_id"),
    "roster": ("course_code", "student_id", "active"),
}
LABELS = {
    "personnel_id": "人员编号", "login_name": "账号", "display_name": "姓名", "roles": "角色", "enabled": "状态",
    "course_code": "课程编号", "name": "课程名称", "teacher_id": "教师账号", "description": "课程说明",
    "join_mode": "加入方式", "student_id": "学生账号", "active": "是否在课",
}
CATEGORY_LABELS = {"people": "人员", "courses": "课程", "teachers": "授课关系", "roster": "学生名册"}
ROLE_VALUES = {"学生": "student", "教师": "teacher", "管理员": "admin"}
JOIN_VALUES = {"开放选课": "open", "课程码加入": "code", "暂不开放": "closed"}
HISTORY_LIMIT = 40
HISTORY_PAGE_SIZE = 12


def template_fields(category):
    return [LABELS[field] for field in FIELDS[category] if field != "personnel_id"]


def field_label(field):
    return LABELS.get(field.split(".")[0], field)


TRUE_VALUES = {"1", "true", "是", "启用"}
FALSE_VALUES = {"0", "false", "否", "停用"}
SPREADSHEET_EXPANSION_FACTOR = 20


class RowError(Exception):
    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


def scalar_text(value):
    if value is None:
        return ""
    return str(value).strip()


def parse_excel(data):
    with ZipFile(BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > IMPORT_FILE_BYTES * SPREADSHEET_EXPANSION_FACTOR:
            fail("SPREADSHEET_TOO_LARGE", 413)
    workbook = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        if not workbook.worksheets:
            fail("INVALID_SPREADSHEET", 422)
        sheet = workbook.worksheets[0]
        sheet.reset_dimensions()
        yield from sheet.iter_rows(values_only=True)
    finally:
        workbook.close()


def table_grid(suffix, data):
    if suffix == ".csv":
        yield from csv.reader(StringIO(data.decode("utf-8-sig")), strict=True)
    elif suffix == ".xlsx":
        yield from parse_excel(data)
    else:
        fail("FILE_TYPE", 422)


def match_table_header(row, headers):
    header = [scalar_text(value) for value in row]
    while header and not header[-1]:
        header.pop()
    labels = set(header)
    matched = next((mapping for mapping in headers if labels == set(mapping)), None)
    if len(labels) != len(header) or matched is None:
        fields = {label for mapping in headers for label in mapping}
        unexpected = next((index for index, label in enumerate(header, 1) if label not in fields), None)
        fail("IMPORT_HEADERS", 422, expected=list(headers[0]), column=unexpected)
    return matched, [matched[label] for label in header]


def table_rows(filename, data, headers, *, limit=IMPORT_ROWS):
    suffix = PurePath(filename).suffix.casefold()
    rows = []
    try:
        with closing(table_grid(suffix, data)) as grid:
            first = next(grid, None)
            if first is None:
                fail("FILE_EMPTY", 422)
            matched, header = match_table_header(first, headers)
            width = len(header)
            for number, values in enumerate(grid, start=2):
                if suffix == ".csv" and number > limit + 1:
                    fail("IMPORT_LIMIT", 422, limit=limit)
                normalized = [scalar_text(value) for value in values]
                if not any(normalized):
                    continue
                if number > limit + 1:
                    fail("IMPORT_LIMIT", 422, limit=limit)
                extra = next((column for column, value in enumerate(normalized[width:], width + 1) if value), None)
                errors = [("表头", f"第 {extra} 列超出表头范围")] if extra is not None else []
                rows.append({
                    "row": number,
                    "values": {
                        field: normalized[index] if index < len(normalized) else ""
                        for index, field in enumerate(header)
                    },
                    "errors": errors,
                })
    except (InvalidFileException, BadZipFile, ParseError, UnicodeError, ValueError, TypeError, KeyError, OSError, csv.Error):
        fail("INVALID_SPREADSHEET", 422)
    if not rows:
        fail("FILE_EMPTY", 422)
    return rows, matched is headers[0]


def read_rows(filename, data, category):
    fields = FIELDS[category]
    chinese = {LABELS[field]: field for field in fields if field != "personnel_id"}
    rows, by_login = table_rows(filename, data, (chinese, {field: field for field in fields}))
    return [{**row, "by_login": by_login} for row in rows]


def boolean_field(values, field):
    value = values[field].casefold()
    if value not in TRUE_VALUES | FALSE_VALUES:
        raise RowError(field, "请填写 true 或 false")
    return value in TRUE_VALUES


def account_ref(db, values, field, role, *, allow_disabled=False, by_login=False):
    key = Account.login_name if by_login else Account.personnel_id
    account = db.scalar(select(Account).where(key == values[field]))
    if account is None or not has_role(account, role) or (not allow_disabled and not account.enabled):
        raise RowError(field, "找不到符合角色或启用状态要求的账号")
    return account


def course_ref(db, term, code):
    course = db.scalar(select(Course).where(Course.term == term, Course.institution_code == code))
    if course is None and code.isascii() and code.isdecimal() and len(code) <= 10:
        course = db.scalar(select(Course).where(Course.term == term, Course.id == int(code)))
    return course


def row_plan(db, category, term, values, by_login=False):
    if category == "people":
        login = db.scalar(select(Account).where(Account.login_name == values["login_name"]))
        identifier = login.personnel_id if by_login and login is not None else values.get("personnel_id")
        role_names = [value.strip() for value in split(r"[|｜、]", values["roles"])]
        body = NewAccount(
            personnel_id=identifier, login_name=values["login_name"], display_name=values["display_name"],
            roles=[ROLE_VALUES.get(value, value) for value in role_names],
            enabled=boolean_field(values, "enabled"), reason="教学基础数据导入",
        )
        person = db.scalar(select(Account).where(Account.personnel_id == body.personnel_id))
        if (login is not None and (person is None or login.id != person.id)) or (person and person.login_name != body.login_name):
            raise RowError("login_name", "登录账号与既有人员编号对应关系不一致")
        if person is not None and person.deleted_at is not None:
            raise RowError("login_name", "该账号已删除，请先在人员管理中恢复")
        before = ManagedAccount.from_account(person).model_dump(mode="json", exclude={"deleted_at"}) if person else None
        unchanged = bool(before and before["display_name"] == body.display_name and
                         set(before["roles"]) == body.roles and before["enabled"] == body.enabled)
        return "same" if unchanged else "change" if person else "new", before, (person, body)
    code = values["course_code"]
    if not code or len(code) > 64:
        raise RowError("course_code", "课程编号需要填写，长度不超过 64")
    course = course_ref(db, term, code)
    before = {"id": course.id, "teacher": course.teacher_id, "name": course.name, "description": course.description,
              "join_mode": course.join_mode, "archived": course.archived_at is not None} if course else None
    if course and course.archived_at is not None:
        raise RowError("course_code", "该课程已结课")
    if category == "courses":
        teacher = account_ref(db, values, "teacher_id", Role.TEACHER, by_login=by_login)
        body = NewCourse(name=values["name"], term=term, description=values["description"],
                         join_mode=JOIN_VALUES.get(values["join_mode"], values["join_mode"]), request_key=uuid4())
        same = course and (course.name, course.description, course.teacher_id, course.join_mode) == (
            body.name, body.description, teacher.id, body.join_mode)
        return "same" if same else "change" if course else "new", before, (course, teacher, body, code)
    if course is None:
        raise RowError("course_code", "目标学期不存在该课程编号")
    if category == "teachers":
        teacher = account_ref(db, values, "teacher_id", Role.TEACHER, by_login=by_login)
        return ("same" if course.teacher_id == teacher.id else "change"), before, (course, teacher)
    active = boolean_field(values, "active")
    student = account_ref(db, values, "student_id", Role.STUDENT, allow_disabled=not active, by_login=by_login)
    member = db.get(CourseMember, (student.id, course.id))
    old = member is not None and member.left_at is None
    before["member"] = {"id": student.id, "active": old, "source": member.source if member else None}
    return ("same" if active == old else "change" if member else "new"), before, (course, student, active)


def preview_rows(db, category, term, rows):
    results, state = [], []
    seen, seen_names = set(), set()
    operations = []
    counts = {"new": 0, "change": 0, "same": 0, "error": 0}
    for row in rows:
        fields = row["values"]
        identity = fields.get("personnel_id", fields.get("login_name")) if category == "people" else fields["course_code"]
        unique = (identity.casefold(), fields.get("student_id", "").casefold()) if category == "roster" else identity.casefold()
        errors = list(row["errors"])
        if unique in seen:
            errors.append(("标识", "本批存在重复记录"))
        seen.add(unique)
        if category == "people":
            login = fields["login_name"].casefold()
            if login in seen_names:
                errors.append(("login_name", "本批存在重复登录账号"))
            seen_names.add(login)
        action, before, operation = "error", None, None
        if not errors:
            try:
                action, before, operation = row_plan(db, category, term, fields, row.get("by_login", False))
            except RowError as error:
                errors.append((error.field, str(error)))
            except ValidationError as error:
                errors.extend((".".join(map(str, issue["loc"])), "字段格式或长度不符合要求")
                              for issue in error.errors(include_input=False))
        counts[action] += 1
        results.append({"row": row["row"], "identity": identity, "action": action,
                        "errors": [{"field": field, "message": message} for field, message in errors],
                        "before": before, "input": fields})
        state.append((action, before, errors))
        if action in ("new", "change"):
            operations.append(operation)
    fingerprint = hashlib.sha256(json.dumps(state, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {"counts": counts, "rows": results}, fingerprint, operations


def batch_summary(batch):
    return {"id": batch.id, "category": batch.category, "term": batch.term, "status": batch.status,
            "created_at": timestamp(batch.created_at), "confirmed_at": timestamp(batch.confirmed_at),
            "counts": batch.preview["counts"]}


def batch_view(batch):
    return {**batch_summary(batch), "rows": batch.preview["rows"], "field_labels": LABELS}


def preview(db, actor, category, term, filename, data):
    require_role(actor, Role.ADMIN)
    rows = read_rows(filename, data, category)
    result, fingerprint, _ = preview_rows(db, category, term, rows)
    batch = ImportBatch(operator_id=actor.id, category=category, term=term, status="preview", rows=rows,
                        preview=result, fingerprint=fingerprint, created_at=utc_now())
    db.add(batch)
    db.flush()
    return batch_view(batch)


def lookup(db, actor, batch_id, *, lock=False):
    require_role(actor, Role.ADMIN)
    batch = db.get(ImportBatch, batch_id, with_for_update=lock, populate_existing=lock)
    if batch is None or batch.operator_id != actor.id:
        fail("NOT_FOUND", 404)
    return batch


def apply_row(db, actor, category, term, operation, prepared_passwords):
    reason = "教学基础数据导入"
    if category == "people":
        person, body = operation
        if person is None:
            create_account(db, actor, body, prepared_password=next(prepared_passwords))
        else:
            update_account(db, actor, person.id, AccountChanges.model_validate(body.model_dump()))
    elif category == "courses":
        course, teacher, body, code = operation
        old = course.teacher_id if course else None
        if course is None:
            course = Course(institution_code=code, term=term, request_key=str(body.request_key), created_at=utc_now())
            db.add(course)
        course.teacher_id = teacher.id
        course.name, course.description, course.join_mode = body.name, body.description, body.join_mode
        if body.join_mode == "code":
            course.join_code = course.join_code or generate_join_code()
        else:
            course.join_code = None
        db.flush()
        event(db, actor, course.id, "course_imported", {"before_teacher": old, "teacher_id": teacher.id})
    elif category == "teachers":
        course, teacher = operation
        event(db, actor, course.id, "teacher_assigned", {"before": course.teacher_id, "after": teacher.id})
        course.teacher_id = teacher.id
    else:
        course, student, active = operation
        set_membership(db, actor, course, student, active, reason, "import")


def confirm(db, actor, batch_id, request):
    token, _ = read_session(request, mutation=True)
    token = require_token(token)
    require_administrator(db, token, mutation=False)
    batch = lookup(db, actor, batch_id)
    if batch.status == "confirmed":
        return batch_view(batch)
    counts = batch.preview["counts"]
    new_accounts = counts["new"] if batch.category == "people" and not counts["error"] else 0
    if new_accounts:
        # Release the read connection before hashing. Authorization and the preview are checked again under locks.
        db.rollback()
    prepared_passwords = iter([prepare_account_password() for _ in range(new_accounts)])

    actor = require_administrator(db, token, mutation=True)
    batch = lookup(db, actor, batch_id, lock=True)
    if batch.status == "confirmed":
        return batch_view(batch)
    if batch.category != "people":
        codes = {row["values"]["course_code"] for row in batch.rows}
        ids = {course.id for code in codes if (course := course_ref(db, batch.term, code)) is not None}
        db.scalars(select(Course.id).where(Course.term == batch.term, Course.id.in_(ids))
                   .order_by(Course.id).with_for_update()).all()
        db.expire_all()
    result, fingerprint, operations = preview_rows(db, batch.category, batch.term, batch.rows)
    if fingerprint != batch.fingerprint:
        fail("IMPORT_STALE", 409, preview=result)
    if result["counts"]["error"]:
        fail("IMPORT_INVALID", 422)
    for operation in operations:
        apply_row(db, actor, batch.category, batch.term, operation, prepared_passwords)
    batch.status = "confirmed"
    batch.confirmed_at = utc_now()
    return batch_view(batch)


def discard_preview(db, actor, batch_id):
    batch = lookup(db, actor, batch_id, lock=True)
    if batch.status != "preview":
        fail("IMPORT_CONFIRMED")
    db.delete(batch)


def pending_confirmation(db, actor):
    query = select(func.count(), func.max(ImportBatch.id)).where(
        ImportBatch.operator_id == actor.id,
        ImportBatch.status == "preview",
        ImportBatch.preview["counts"]["error"].as_integer() == 0,
    )
    count, latest_id = db.execute(query).one()
    return count, latest_id


def history(db, actor, *, summary=False, before=None):
    require_role(actor, Role.ADMIN)
    query = select(ImportBatch).where(ImportBatch.operator_id == actor.id).order_by(ImportBatch.id.desc())
    if before is not None:
        query = query.where(ImportBatch.id < before)
    if not summary:
        return [batch_view(batch) for batch in db.scalars(query.limit(HISTORY_LIMIT))]
    batches = list(db.scalars(query.limit(HISTORY_PAGE_SIZE + 1)))
    items = [batch_summary(batch) for batch in batches[:HISTORY_PAGE_SIZE]]
    return {"items": items, "next_before": items[-1]["id"] if len(batches) > HISTORY_PAGE_SIZE else None}
