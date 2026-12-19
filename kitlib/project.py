"""프로젝트에 키트를 설치하고 갱신한다."""
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

KIT_VERSION = "0.5.0"
KIT = Path(__file__).resolve().parent.parent
TEMPLATE = KIT / "template"
CHECK_TOML = "harness/check.toml"
# 종류마다 템플릿 폴더와 설치 기록의 위치가 다르다. 한 폴더에는 한 종류만 설치한다.
KINDS = ("code", "work")
KIND_NAMES = {"code": "코딩용", "work": "업무용"}
TEMPLATES = {"code": TEMPLATE, "work": KIT / "template-work"}
MANIFESTS = {"code": "harness/.kit-manifest.json", "work": ".agents/.kit-manifest.json"}
MANIFEST = MANIFESTS["code"]
SYSTEM_PROMPT = KIT / "examples/work-system-prompt.txt"
HOOK_MARK = "# open-model-kit"

# 다른 훅 사이에 끼워도 되도록 괄호로 묶고, 실패할 때만 훅을 끝낸다.
HOOK_BLOCK = """{begin}
(
  if [ ! -f {check} ]; then
    if [ "${{KIT_ALLOW_PROTECTED:-}}" != 1 ] && git cat-file -e {committed} 2>/dev/null; then
      echo "harness/check.py가 없어 커밋을 막았습니다. 지웠다면 되살리세요: git checkout HEAD -- "{check} >&2
      echo "키트를 정말 빼려는 사람은 환경 변수 KIT_ALLOW_PROTECTED=1을 주고 커밋하세요." >&2
      exit 1
    fi
    echo "이 브랜치에는 harness/check.py가 없어 검사하지 않았습니다." >&2
    exit 0
  fi
  if [ "${{KIT_ALLOW_PROTECTED:-}}" != 1 ]; then
    git diff --quiet --diff-filter=M HEAD -- {check} 2>/dev/null
    if [ $? -eq 1 ]; then
      echo "검사 스크립트가 바뀌어 커밋을 막았습니다: "{check} >&2
      echo "직접 고쳤다면 되돌리고, 아니면 사용자에게 알리세요. 사람은 KIT_ALLOW_PROTECTED=1을 주고 커밋합니다." >&2
      exit 1
    fi
  fi
  cd {folder} || exit 1
  PY={python}
  if [ ! -x "$PY" ]; then
    PY=
    for c in python py python3; do
      if "$c" -c "import tomllib" >/dev/null 2>&1; then PY=$c; break; fi
    done
  fi
  if [ -z "$PY" ]; then
    echo "Python 3.11 이상을 찾지 못해 커밋을 막았습니다. Python을 설치한 뒤 kit.py init을 다시 실행하세요." >&2
    exit 1
  fi
  "$PY" -I -S harness/check.py commit
  status=$?
  [ "$status" -eq 2 ] && exit 0
  exit "$status"
) || exit 1
{end}
"""


class ManifestError(Exception):
    pass


def run_from_path(command, **kwargs):
    """Windows는 실행 중인 Python의 폴더를 PATH보다 먼저 찾는다. 터미널과 같은 결과가 나오게 PATH만 본다."""
    path = shutil.which(command[0])
    if path is None:
        raise FileNotFoundError(command[0])
    return subprocess.run([path, *command[1:]], **kwargs)


def find_python(candidates=("python", "py", "python3"), run=run_from_path):
    """이름만 있고 실행되지 않는 껍데기(Windows 스토어)가 있어 실제로 돌려 본다."""
    for name in candidates:
        try:
            result = run([name, "-c", "import sys; sys.exit(sys.version_info < (3, 11))"],
                         stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if result.returncode == 0:
            return name
    return f'"{sys.executable}"'


def template_files(python, root=TEMPLATE):
    files = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8").replace("{{PYTHON}}", python)
    files["AGENTS.md"] = files["AGENTS.md"].replace("{{CHECK}}", f"{python} harness/check.py")
    return files


def file_hash(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def read_text(path):
    """사용자 파일은 UTF-8이 아닐 수 있으므로 깨진 글자가 있어도 멈추지 않는다."""
    return path.read_text(encoding="utf-8", errors="replace")


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def installed_kind(target):
    """설치된 종류. 설치 기록이 없으면 None."""
    found = [kind for kind in KINDS if (target / MANIFESTS[kind]).exists()]
    if len(found) > 1:
        both = ", ".join(f"{MANIFESTS[kind]}({KIND_NAMES[kind]})" for kind in found)
        raise ManifestError(f"이 폴더에 설치 기록이 둘 있습니다: {both}. 한 폴더에는 한 종류만 설치합니다. "
                            "쓰지 않는 쪽의 기록 파일을 지운 뒤 다시 실행하세요.")
    return found[0] if found else None


def load_manifest(target, kind="code"):
    name = MANIFESTS[kind]
    try:
        data = json.loads((target / name).read_text(encoding="utf-8-sig"))
        return {"version": str(data["version"]), "python": str(data["python"]), "files": dict(data["files"])}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ManifestError(f"{name} 파일이 깨져 있습니다. 병합 충돌 표시가 남았는지 보고, "
                            "git에 있던 내용으로 되돌린 뒤 다시 실행하세요.") from None


def save_manifest(target, version, python, hashes, kind="code"):
    data = {"version": version, "python": python, "files": dict(sorted(hashes.items()))}
    if kind != "code":                                   # 코딩용 기록의 형식은 바꾸지 않는다
        data = {"kind": kind, **data}
    write_text(target / MANIFESTS[kind], json.dumps(data, ensure_ascii=False, indent=1) + "\n")


def node_commands(target):
    """(린트, 테스트) 명령. 없으면 None."""
    try:
        scripts = json.loads((target / "package.json").read_text(encoding="utf-8-sig"))["scripts"]
        lint, test = scripts.get("lint"), scripts.get("test")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None, None
    has_test = test and "no test specified" not in test  # npm init이 넣는 빈 테스트
    return "npm run lint" if lint else None, "npm test" if has_test else None


def python_commands(target):
    settings = "".join(read_text(p) for p in [target / "pyproject.toml", *target.glob("requirements*.txt")]
                       if p.is_file())
    has_ruff = "ruff" in settings or any((target / n).is_file() for n in ("ruff.toml", ".ruff.toml"))
    test = None
    sources = [read_text(p) for p in target.glob("tests/**/test_*.py")]
    if "pytest" in settings or any("pytest" in s or re.search(r"(?m)^(async )?def test_", s) for s in sources):
        test = "{python} -m pytest -q"
    elif any(target.glob("tests/test_*.py")):
        test = "{python} -m unittest discover -s tests"
    return "{python} -m ruff check ." if has_ruff else None, test


def suggest_commands(target):
    quick, full = [], []
    for lint, test in (node_commands(target), python_commands(target)):
        commands = [c for c in (lint, test) if c]
        quick += commands[:1]
        full += commands
    return quick, full


def install_hook(target):
    def git(*args):
        return subprocess.run(["git", *args], cwd=target, stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", errors="replace")
    try:
        result = git("rev-parse", "--show-prefix", "--git-path", "hooks")
    except OSError:
        result = None
    if result is None or result.returncode != 0:
        return ("git 저장소가 아니라서 커밋 관문을 설치하지 않았습니다. "
                "'git init'을 한 뒤 kit.py init을 다시 실행하세요.")
    prefix, hooks = result.stdout.splitlines()
    begin = f"{HOOK_MARK} begin: {prefix or './'}"
    end = f"{HOOK_MARK} end: {prefix or './'}"
    block = HOOK_BLOCK.format(begin=begin, end=end, check=shlex.quote(f"{prefix}harness/check.py"),
                              committed=shlex.quote(f"HEAD:{prefix}harness/check.py"),
                              folder=shlex.quote(prefix.rstrip("/") or "."),
                              python=shlex.quote(Path(sys.executable).as_posix()))
    hook = target / hooks / "pre-commit"
    current = read_text(hook) if hook.is_file() else None
    done = "커밋 관문을 설치했습니다. 커밋할 때마다 전체 검사를 돌립니다."
    if current is not None and f"{begin}\n" in current and f"{end}\n" in current:
        before, rest = current.split(f"{begin}\n", 1)
        text = before + block + rest.split(f"{end}\n", 1)[1]
    elif current is not None and HOOK_MARK in current:  # 같은 저장소의 다른 폴더에 먼저 설치한 경우
        before, rest = current.split(HOOK_MARK, 1)
        text = before + block + HOOK_MARK + rest
    elif current is None and git("config", "--get", "core.hooksPath").returncode != 0:
        text = "#!/bin/sh\n" + block
    else:
        return (f"이미 쓰는 git 훅이 있어 손대지 않았습니다. 커밋 관문을 쓰려면 {hook} 파일의 "
                f"첫 줄(#!/bin/sh) 바로 다음에 아래 내용을 넣으세요. 파일 끝에 넣으면 실행되지 않을 수 있습니다.\n\n{block}")
    if text != current:
        write_text(hook, text)
        os.chmod(hook, 0o755)
    return done


def configure_checks(target, text, ask):
    """check.toml의 내용. 제안한 명령은 동의를 받아야 들어간다."""
    quick, full = suggest_commands(target)
    if not full:
        print(f"검사 명령을 찾지 못했습니다. {CHECK_TOML}의 quick과 full을 직접 채우세요.")
        return text
    print("찾은 검사 명령")
    print(f"  quick: {quick}\n  full: {full}")
    if not ask(f"이 명령을 {CHECK_TOML}에 적을까요?"):
        print(f"비워 두었습니다. {CHECK_TOML}을 직접 채우세요.")
        return text
    for key, commands in (("quick", quick), ("full", full)):
        text = text.replace(f"\n{key} = []\n", f"\n{key} = {json.dumps(commands, ensure_ascii=False)}\n")
    return text


def init_work(target):
    """업무용 템플릿. 묻지 않고, 검사 스크립트와 git 훅을 넣지 않는다."""
    manifest = load_manifest(target, "work")
    version, python = (manifest["version"], manifest["python"]) if manifest else (KIT_VERSION, find_python())
    installed = manifest["files"] if manifest else {}
    hashes, kept = dict(installed), []
    for name, text in template_files(python, TEMPLATES["work"]).items():
        path = target / name
        if not path.exists():
            write_text(path, text)
            print(f"  설치함     {name}")
            hashes[name] = file_hash(text)
        elif file_hash(read_text(path)) in (file_hash(text), installed.get(name)):
            print(f"  이미 있음  {name}")
            hashes[name] = file_hash(read_text(path))
        else:
            print(f"  그대로 둠  {name}")
            kept.append(name)
    if manifest is None or hashes != installed:
        save_manifest(target, version, python, hashes, "work")
    if kept:
        print(f"이미 있던 파일은 바꾸지 않았습니다. 필요하면 {TEMPLATES['work']}의 내용을 직접 합치세요: {', '.join(kept)}")
    print(f"업무용 템플릿을 설치했습니다. 채팅 도구의 시스템 프롬프트에 넣을 문구는 {SYSTEM_PROMPT}에 있습니다.")
    return 0


def init(target, ask, kind=None):
    if not target.is_dir():
        print(f"폴더가 없습니다: {target}")
        return 1
    installed_as = installed_kind(target)
    kind = kind or installed_as or "code"
    if installed_as and installed_as != kind:            # 파일을 쓰기 전에 거절한다
        print(f"이 폴더에는 {KIND_NAMES[installed_as]} 키트가 설치돼 있습니다. 한 폴더에는 한 종류만 설치합니다. "
              f"{KIND_NAMES[kind]} 템플릿은 다른 폴더에 설치하세요.")
        return 1
    if kind == "work":
        return init_work(target)
    manifest = load_manifest(target)
    # 이미 설치된 프로젝트면 팀이 커밋한 설정을 따른다. 바꾸면 보호된 파일이 바뀌어 커밋이 막힌다.
    version, python = (manifest["version"], manifest["python"]) if manifest else (KIT_VERSION, find_python())
    installed = manifest["files"] if manifest else {}
    hashes, kept = dict(installed), []
    configured = True
    for name, text in template_files(python).items():
        path = target / name
        if name == CHECK_TOML and path.exists() and file_hash(read_text(path)) == file_hash(text):
            new = configure_checks(target, text, ask)  # 아직 비어 있으면 다시 제안한다
            configured = new != text
            if configured:
                write_text(path, new)
            print(f"  {'채움      ' if configured else '이미 있음 '} {name}")
        elif name == CHECK_TOML and not path.exists():
            new = configure_checks(target, text, ask)
            configured = new != text
            write_text(path, new)
            print(f"  설치함     {name}")
        elif not path.exists():
            write_text(path, text)
            print(f"  설치함     {name}")
            hashes[name] = file_hash(text)
        elif name == CHECK_TOML or file_hash(read_text(path)) in (file_hash(text), installed.get(name)):
            print(f"  이미 있음  {name}")
            if name != CHECK_TOML:
                hashes[name] = file_hash(read_text(path))
        else:
            print(f"  그대로 둠  {name}")
            kept.append(name)
    if manifest is None or hashes != installed:
        save_manifest(target, version, python, hashes)
    if kept:
        print(f"이미 있던 파일은 바꾸지 않았습니다. 필요하면 {TEMPLATE}의 내용을 직접 합치세요: {', '.join(kept)}")
    if ask("커밋할 때 전체 검사를 돌리는 git 훅을 설치할까요?"):
        print(install_hook(target))
        if not configured:
            print(f"단, {CHECK_TOML}의 full이 비어 있어 아직 아무것도 검사하지 않습니다. 먼저 채우세요.")
    else:
        print("커밋 관문을 설치하지 않았습니다. 나중에 설치하려면 kit.py init을 다시 실행하세요.")
    return 0


def update(target, files=None):
    """키트의 새 파일을 반영한다. 사용자가 고치거나 지운 파일은 그대로 두고 알린다."""
    kind = installed_kind(target)
    manifest = load_manifest(target, kind) if kind else None
    if manifest is None:
        print(f"{target}에 키트가 설치돼 있지 않습니다. 먼저 kit.py init을 실행하세요.")
        return 1
    record = MANIFESTS[kind]
    if files is None:
        files = template_files(manifest["python"], TEMPLATES[kind])
    hashes = dict(manifest["files"])
    changed, edited = [], False
    for name, text in files.items():
        if name == CHECK_TOML or (kind == "work" and name.startswith("examples/")):
            continue                                     # 사람이 채우거나 바꿔 넣는 파일은 건드리지 않는다
        path = target / name
        if not path.exists():
            if name in hashes:
                print(f"  지운 파일   {name} (다시 만들지 않음)")
                continue
            print(f"  추가함     {name}")
        else:
            current = read_text(path)
            if file_hash(current) == file_hash(text):
                hashes[name] = file_hash(text)
                continue
            if file_hash(current) != hashes.get(name):
                edited = True
                print(f"  그대로 둠  {name} (직접 고친 파일. 키트의 새 내용과 다른 점은 아래와 같음)")
                print("\n".join(difflib.unified_diff(current.splitlines(), text.splitlines(),
                                                     "지금 파일", "키트의 새 파일", lineterm="")))
                continue
            print(f"  갱신함     {name}")
        write_text(path, text)
        hashes[name] = file_hash(text)
        changed.append(name)

    before = read_text(target / record)
    save_manifest(target, KIT_VERSION, manifest["python"], hashes, kind)
    if read_text(target / record) != before:
        changed.append(record)
    if not changed and not edited:
        print("바뀐 것이 없습니다.")
    if changed == [record] and kind == "work":
        print(f"바뀐 파일은 없고, 설치 기록의 키트 버전만 {KIT_VERSION}(으)로 올렸습니다.")
    if kind == "code" and any(name.startswith("harness/") for name in changed):
        print("harness/ 파일이 바뀌었습니다. 내용을 확인한 뒤 사람이 환경 변수 KIT_ALLOW_PROTECTED=1을 주고 커밋하세요.")
    return 0
