"""Build distribution artifacts from a clean staging area, preserving local IDE configuration."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

from configure_site import validate_domain

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps/web"
NATIVE = ROOT / "apps/harmony"
DEPLOY = ROOT / "deploy"
PREVIEW_HOST = "unconfigured.invalid"


def executable(name):
    result = shutil.which(name + ".cmd") or shutil.which(name)
    if not result:
        raise SystemExit(f"未找到 {name}，请先安装并配置 PATH。")
    return result


def license_text():
    source = (WEB / "public/assets/campus-photo-license.txt").read_text(encoding="utf-8")
    return source.split("将军路校区主楼正面")[0].rstrip() + "\n发布包登录页、学生与教师工作台采用教学楼照片，管理员工作台采用校门雪景。\n"


def verify_native(path, origin):
    with ZipFile(path) as package:
        entries = [name for name in package.namelist() if name.endswith(".hap")]
        if len(entries) != 1 or package.testzip():
            raise RuntimeError("请检查发布包中的 HAP 模块。")
        with ZipFile(io.BytesIO(package.read(entries[0]))) as hap:
            config, = [name for name in hap.namelist() if name.endswith("/weishi-runtime.json")]
            if json.loads(hap.read(config))["apiOrigin"] != origin or hap.testzip():
                raise RuntimeError("发行包服务地址或校验失败。")
            return json.loads(hap.read("module.json"))["app"]["versionName"]


def harmony(stage, output, host, signing_config, signing_profile):
    project = stage / "harmony"
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=NATIVE).decode().split("\0")
    for name in filter(None, tracked):
        target = project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(NATIVE / name, target)
    # Read the committed profile for unsigned builds. The working profile can hold local signing settings.
    profile = project / "build-profile.json5"
    profile.write_bytes(subprocess.check_output(["git", "show", "HEAD:apps/harmony/build-profile.json5"], cwd=ROOT))
    resources = project / "entry/src/main/resources"
    origin = "https://" + host
    (resources / "rawfile/weishi-runtime.json").write_text(json.dumps({"apiOrigin": origin}), encoding="utf-8")
    shutil.copyfile(WEB / "src/assets/campus-architecture.webp", resources / "base/media/campus_main.webp")
    (resources / "rawfile/campus_photo_license.txt").write_text(license_text(), encoding="utf-8")
    strings = resources / "base/element/string.json"
    data = json.loads(strings.read_text(encoding="utf-8-sig"))
    for entry in data["string"]:
        if entry["name"] == "campus_photo_license":
            entry["value"] = "校园照片作者为 SSYoung、Zhou Guanhuai，采用 CC BY-SA 4.0。"
    strings.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    cli = executable("devecocli")
    subprocess.run([cli, "check", "arkts"], cwd=project, check=True)
    args = [cli, "build", "--build-mode", "release", "--assemble-type", "assembleApp", "--product", "default"]
    if signing_config:
        shutil.copyfile(signing_profile, profile)
        args += ["--signing-config", signing_config]
    try:
        subprocess.run(args, cwd=project, check=True)
    finally:
        if signing_config:
            profile.unlink(missing_ok=True)
    suffix = "signed" if signing_config else "unsigned"
    artifacts = list((project / "build").rglob(f"*-{suffix}.app"))
    if len(artifacts) != 1:
        raise RuntimeError(f"预期一个 {suffix} APP，实际产物为 {[p.name for p in (project/'build').rglob('*.app')]}")
    version = verify_native(artifacts[0], origin)
    purpose = "preview-only" if host == PREVIEW_HOST else host
    dest = output / f"weishi-{version}-{purpose}-{suffix}.app"
    shutil.copyfile(artifacts[0], dest)
    return dest


def website(stage, output):
    bundle = stage / "weishi-site"
    web = bundle / "web"
    subprocess.run([executable("npm"), "run", "build", "--", "--mode", "distribution", "--outDir", str(web)],
                   cwd=WEB, check=True)
    (web / "assets/campus-photo-license.txt").write_text(license_text(), encoding="utf-8")
    if any(web.rglob("campus-main*.webp")) or any(web.rglob("campus-yan-lake*.webp")):
        raise RuntimeError("网站仍有课程演示专用照片。")
    for name in ["Dockerfile", "Caddyfile", "compose.yaml", "README.md", ".dockerignore"]:
        shutil.copyfile(DEPLOY / name, bundle / name)
    shutil.copyfile(ROOT / "tools/configure_site.py", bundle / "configure_site.py")
    api = ROOT / "services/api"
    for name in ["app", "migrations"]:
        for source in (api / name).rglob("*.py"):
            if source.name == "seed_demo.py":
                continue
            dest = bundle / "api" / source.relative_to(api)
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(source, dest)
    for name in ["requirements.txt", "alembic.ini", "bootstrap_admin.py"]:
        shutil.copyfile(api / name, bundle / "api" / name)
    dest = output / "weishi-site.zip"
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as archive:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(stage))
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["web", "harmony"])
    parser.add_argument("--domain", type=validate_domain)
    parser.add_argument("--signing-config")
    parser.add_argument("--signing-profile", type=Path, help="本机含发布签名配置的 build-profile.json5")
    args = parser.parse_args()
    if args.signing_config or args.signing_profile:
        if args.only == "web" or not args.domain or not args.signing_config or not args.signing_profile:
            parser.error("鸿蒙签名打包需要同时指定 --domain、--signing-config、--signing-profile。")
        args.signing_profile = args.signing_profile.resolve()
        if not args.signing_profile.is_file():
            parser.error("找不到本机签名配置文件。")
    output = ROOT / "share" / "release"
    output.mkdir(parents=True, exist_ok=True)
    (ROOT / ".cache").mkdir(exist_ok=True)
    parent = (ROOT / ".cache").resolve()
    stage = Path(tempfile.mkdtemp(dir=parent, prefix="dist_"))
    try:
        products = []
        if args.only != "harmony":
            products.append(website(stage, output))
        if args.only != "web":
            products.append(harmony(stage, output, args.domain or PREVIEW_HOST, args.signing_config, args.signing_profile))
        for path in products:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            path.with_suffix(path.suffix + ".sha256").write_text(f"{digest}  {path.name}\n", encoding="utf-8")
            print(path.name, digest)
    finally:
        # A Windows build daemon can keep an empty directory open after assembly.
        if stage.resolve().parent == parent and stage.name.startswith("dist_"):
            shutil.rmtree(stage, ignore_errors=True)
            if stage.exists():
                print("构建工具仍占用临时目录，保留在本地缓存。")


if __name__ == "__main__":
    main()
