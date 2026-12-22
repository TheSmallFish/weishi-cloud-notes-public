"""Select the current Harmony project without IDE state, generated runtime or signing data."""
import json
from pathlib import Path
import re

NATIVE = Path(__file__).resolve().parents[1] / "apps/harmony"
CONFIG = (
    ".gitignore", "LICENSE-TEMPLATE.txt", "build-profile.json5", "code-linter.json5",
    "hvigor/hvigor-config.json5", "hvigorfile.ts", "oh-package.json5", "oh-package-lock.json5",
    "weishi-runtime.example.json", "AppScope/app.json5", "entry/.gitignore",
    "entry/build-profile.json5", "entry/hvigorfile.ts", "entry/obfuscation-rules.txt",
    "entry/oh-package.json5", "entry/src/main/module.json5",
)


def unsigned_profile(text):
    # The project profile uses JSON with optional trailing commas. Fail closed on other syntax.
    tokens = r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])'
    clean = re.sub(tokens, lambda m: "" if m[0] == "," else m[0], text)
    try:
        data = json.loads(clean)
    except ValueError as exc:
        raise ValueError("请用工程原有的双引号 JSON 格式保存 build-profile.json5。") from exc
    data["app"]["signingConfigs"] = []
    for product in data["app"]["products"]:
        product.pop("signingConfig", None)
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def source_files(root=NATIVE):
    names = set(CONFIG)
    for folder in ("AppScope/resources", "entry/src/main/resources", "entry/src/main/ets"):
        for path in (root / folder).rglob("*"):
            if path.is_file() and path.suffix in {".ets", ".json", ".png", ".webp", ".svg", ".txt"}:
                names.add(path.relative_to(root).as_posix())
    names.discard("entry/src/main/resources/rawfile/weishi-runtime.json")
    for name in sorted(names):
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
            raise ValueError(f"工程路径异常 {name}")
        if name == "build-profile.json5":
            yield name, unsigned_profile(path.read_text(encoding="utf-8-sig"))
        else:
            yield name, path.read_bytes()


def stage_project(project, *, keep_signature=False):
    for name, content in source_files():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if keep_signature and name == "build-profile.json5" and path.exists():
            continue
        path.write_bytes(content)
