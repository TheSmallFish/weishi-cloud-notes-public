"""Stage and build a HarmonyOS test package for a specified acceptance address."""
import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from zipfile import ZipFile

from harmony_source import source_files, stage_project
from package_release import ROOT, executable

COMPAT_LEVEL = "4.0.0(10)"
COMPAT_VERSION = 40000010
DEFAULT_ORIGIN = "http://10.0.2.2:18180"
LAB_NETWORKS = tuple(ipaddress.IPv4Network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def acceptance_origin(value: str) -> str:
    try:
        url = urlsplit(value.strip())
        port = url.port or (443 if url.scheme == "https" else 80)
        if port == 0:
            raise ValueError
        if url.path not in ("", "/") or url.query or url.fragment or url.username or url.password:
            raise ValueError
        if url.scheme == "http":
            address = ipaddress.IPv4Address(url.hostname)
            if not any(address in network for network in LAB_NETWORKS):
                raise ValueError
        elif url.scheme != "https" or not url.hostname:
            raise ValueError
        return f"{url.scheme}://{url.netloc}"
    except ValueError as error:
        raise argparse.ArgumentTypeError("请输入 HTTPS 服务地址或 HTTP 私有局域网 IPv4 地址，保留端口，省略路径。") from error


def stage(origin: str) -> Path:
    # Keep signing changes and generated resources in the test project between runs.
    digest = hashlib.sha256(origin.encode("utf-8"))
    for name, content in source_files():
        digest.update(name.encode("utf-8"))
        digest.update(hashlib.sha256(content).digest())
    identity = digest.hexdigest()[:12]
    project = ROOT / ".cache" / "harmony-acceptance" / identity / "apps" / "harmony"
    profile = project / "build-profile.json5"
    reuse_profile = profile.is_file()
    stage_project(project, keep_signature=True)
    if not reuse_profile:
        config = profile.read_text(encoding="utf-8")
        config = re.sub(r'("compatibleSdkVersion"\s*:\s*)"[^"]+"', rf'\g<1>"{COMPAT_LEVEL}"', config)
        config = re.sub(r'("useNormalizedOHMUrl"\s*:\s*)true', r'\g<1>false', config)
        profile.write_text(config, encoding="utf-8")
    (project / "entry/src/main/resources/rawfile/weishi-runtime.json").write_text(
        json.dumps({"apiOrigin": origin}), encoding="utf-8"
    )
    return project


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", type=acceptance_origin, default=DEFAULT_ORIGIN)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    project = stage(args.origin)
    print(f"验收工程 {project}", flush=True)
    if args.prepare_only:
        return
    subprocess.run([executable("devecocli"), "build", "--assemble-type", "assembleHap", "--build-mode", "debug"],
                   cwd=project, check=True)
    output = project / "entry/build/default/outputs/default"
    artifacts = sorted(output.glob("*.hap"))
    if not artifacts:
        raise RuntimeError("构建没有生成 HAP。")
    for artifact in artifacts:
        with ZipFile(artifact) as package:
            module = json.loads(package.read("module.json"))
            runtime, = [name for name in package.namelist() if name.endswith("/weishi-runtime.json")]
            if module["app"]["minAPIVersion"] != COMPAT_VERSION or json.loads(package.read(runtime))["apiOrigin"] != args.origin:
                raise RuntimeError("调试包中的版本或服务地址与验收配置不一致。")
        print(f"验收调试包 {artifact}")


if __name__ == "__main__":
    main()
