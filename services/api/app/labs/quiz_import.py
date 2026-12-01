from string import ascii_uppercase

from pydantic import ValidationError

from ..settings import IMPORT_ROWS
from .access import fail
from .imports import table_rows
from .schemas import QUIZ_MAX_OPTIONS, QUIZ_MAX_QUESTIONS, QuizQuestion


OPTION_KEYS = ascii_uppercase[:QUIZ_MAX_OPTIONS]
HEADERS = {
    "题干": "prompt",
    **{f"选项{key}": key for key in OPTION_KEYS},
    "正确选项": "correct",
    "分值": "points",
    "解析": "explanation",
}
PROBLEMS = {
    "prompt": "题干必填，最多 4000 字符",
    "options": "请填写至少两个选项，每个选项最多 120 字符",
    "correct": "正确选项必须是本行已填写的选项字母",
    "points": "分值必须是大于 0 的数字",
    "explanation": "解析最多 4000 字符",
}


def parse_questions(filename, data):
    rows, _ = table_rows(filename, data, (HEADERS,), limit=min(IMPORT_ROWS, QUIZ_MAX_QUESTIONS))
    questions, issues = [], []
    for row in rows:
        values = row["values"]
        options = [values[key] for key in OPTION_KEYS]
        while options and not options[-1]:
            options.pop()
        letter = values["correct"].upper()
        problems = [message for _, message in row["errors"]]
        if any(not value for value in options):
            problems.append("请从选项 A 起连续填写，选项之间不要留空")
        if len(letter) != 1 or letter not in OPTION_KEYS[:len(options)]:
            problems.append(PROBLEMS["correct"])
        if not problems:
            try:
                question = QuizQuestion(
                    prompt=values["prompt"], options=options, correct=OPTION_KEYS.index(letter),
                    points=values["points"], explanation=values["explanation"],
                )
                questions.append(question)
            except ValidationError as error:
                problems.extend(PROBLEMS[item["loc"][0]] for item in error.errors())
        if problems:
            issues.append({"row": row["row"], "problems": list(dict.fromkeys(problems))})
    if issues:
        fail("QUIZ_IMPORT_ROWS", 422, rows=issues)
    return questions
