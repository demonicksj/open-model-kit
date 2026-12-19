"""평가 실행기: 과제와 설정을 읽고, 에이전트 명령을 돌려 채점한다."""
import datetime
import fnmatch
import functools
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

from kitlib.project import TEMPLATE, find_python, template_files

KIT = TEMPLATE.parent
TYPES = ("버그 수정", "기능 추가", "여러 파일 수정", "요구가 덜 적힌 과제", "긴 탐색", "후보가 여럿")
LANGUAGES = ("python", "javascript")
KITS = ("none", "v1", "current", "ko")
KIT_ROOTS = {"v1": KIT / "evals/kits/v1", "current": TEMPLATE, "ko": TEMPLATE}
OVERLAYS = {"ko": KIT / "evals/kits/ko"}   # 지금 키트 위에 덮어쓰는 파일. 한국어판은 규칙과 스킬만 다르다
FOOTER = ("\n\n테스트 명령: {visible}\n물어볼 사람은 없습니다. "
          "끝나면 마지막 줄에 `RESULT: done` 또는 `RESULT: failed`만 쓰세요.")
TEST_TIMEOUT = 300
NOT_FOUND_CODES = (127, 9009)   # 셸이 프로그램을 찾지 못했을 때의 종료 코드 (sh, cmd)
LANGUAGE_TOOLS = {"javascript": "node"}   # Python 과제는 실행 중인 Python으로 돌린다
GIVE_UP_AFTER = 5   # 처음 이만큼이 모두 무효면 설정 문제로 보고 멈춘다


@dataclass
class Task:
    id: str
    type: str
    language: str
    prompt: str
    visible: list[str]
    hidden: list[str]
    allowed: list[str]
    path: Path


@dataclass
class Condition:
    name: str
    kit: str
    agent_command: str


@dataclass
class Config:
    runs: int
    timeout_seconds: int
    seed: int
    results: Path
    tasks: Path
    conditions: list[Condition]


def read_toml(path, what):
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise ValueError(f"{what}: {path.name}을 읽지 못했습니다. {e}") from e


def strings(value):
    return isinstance(value, list) and bool(value) and all(isinstance(v, str) and v for v in value)


def load_task(folder):
    what = f"과제 {folder.name}"
    data = read_toml(folder / "task.toml", what)
    missing = [k for k in ("type", "language", "prompt", "visible", "hidden", "allowed") if k not in data]
    if missing:
        raise ValueError(f"{what}: task.toml에 {', '.join(missing)} 항목이 없습니다.")
    if data["type"] not in TYPES:
        raise ValueError(f"{what}: type이 {data['type']!r}입니다. {', '.join(TYPES)} 가운데 하나여야 합니다.")
    if data["language"] not in LANGUAGES:
        raise ValueError(f"{what}: language가 {data['language']!r}입니다. python 또는 javascript여야 합니다.")
    if not isinstance(data["prompt"], str) or not data["prompt"].strip():
        raise ValueError(f"{what}: prompt가 비어 있습니다.")
    for key in ("visible", "hidden", "allowed"):
        if not strings(data[key]):
            raise ValueError(f"{what}: {key}는 비어 있지 않은 글자 목록이어야 합니다.")
    return Task(folder.name, data["type"], data["language"], data["prompt"].strip(),
                data["visible"], data["hidden"], data["allowed"], folder)


def load_tasks(folder):
    """과제 폴더들을 id순으로 읽는다. task.toml이 없는 폴더는 과제가 아니다."""
    folder = Path(folder)
    return [load_task(p) for p in sorted(folder.iterdir()) if (p / "task.toml").is_file()]


def whole_number(data, key, default):
    value = data.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"설정: {key}는 1 이상의 정수여야 합니다. 지금 값: {value!r}")
    return value


def load_config(path):
    path = Path(path)
    data = read_toml(path, "설정")
    base = path.parent
    conditions = []
    for item in data.get("conditions", []):
        missing = [k for k in ("name", "kit", "agent_command") if not isinstance(item.get(k), str) or not item[k]]
        if missing:
            raise ValueError(f"설정: [[conditions]]에 {', '.join(missing)} 항목이 없습니다.")
        if item["kit"] not in KITS:
            raise ValueError(f"설정: 조건 {item['name']}의 kit이 {item['kit']!r}입니다. "
                             f"{', '.join(KITS)} 가운데 하나여야 합니다.")
        if "{prompt_file}" not in item["agent_command"]:
            raise ValueError(f"설정: 조건 {item['name']}의 agent_command에 {{prompt_file}}이 없습니다. "
                             "지시문을 에이전트에게 넘길 자리가 필요합니다.")
        if item["name"] in [c.name for c in conditions]:
            raise ValueError(f"설정: 조건 이름 {item['name']}이 두 번 나옵니다.")
        conditions.append(Condition(item["name"], item["kit"], item["agent_command"]))
    if not conditions:
        raise ValueError("설정: [[conditions]]가 하나도 없습니다.")
    for key in ("results", "tasks"):
        if key in data and not isinstance(data[key], str):
            raise ValueError(f"설정: {key}는 폴더 경로여야 합니다.")
    return Config(whole_number(data, "runs", 3), whole_number(data, "timeout_seconds", 1800),
                  whole_number(data, "seed", 1), base / data.get("results", "eval-results"),
                  base / data["tasks"] if "tasks" in data else KIT / "evals/tasks", conditions)


class Invalid(Exception):
    """에이전트 명령이 시작되지 않아 채점할 수 없는 실행."""


def decode(data):
    """Windows 명령의 출력에는 CP949가 섞여 나올 수 있어 줄마다 판단한다."""
    lines = []
    for raw in data.splitlines(keepends=True):
        try:
            lines.append(raw.decode("utf-8"))
        except UnicodeDecodeError:
            lines.append(raw.decode("cp949" if os.name == "nt" else "utf-8", errors="replace"))
    return "".join(lines).replace("\r\n", "\n")


def clean_env():
    """실행기가 직접 부르는 git과 테스트는 바깥 git의 환경 변수를 물려받지 않는다."""
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}


def git(cwd, *args):
    result = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=cwd, env=clean_env(),
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if result.returncode:
        raise RuntimeError(f"git {args[0]}가 실패했습니다. {decode(result.stderr).strip()}")
    return result.stdout


def kill_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)],
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        import signal
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def run_shell(command, cwd, timeout, log, env):
    """명령을 돌려 (종료 코드, 시간 초과 여부, 걸린 초)를 돌려준다. 출력은 log 파일 끝에 붙인다."""
    started = time.monotonic()
    with open(log, "ab") as out:
        process = subprocess.Popen(command, shell=True, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                   stdout=out, stderr=subprocess.STDOUT, start_new_session=os.name != "nt")
        try:
            process.wait(timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            kill_tree(process)
            timed_out = True
        except BaseException:   # Ctrl+C로 끊을 때 에이전트를 남기지 않는다
            kill_tree(process)
            raise
    return process.returncode, timed_out, round(time.monotonic() - started, 1)


def remove_tree(path):
    """git이 만든 읽기 전용 파일도 지운다. 남은 프로그램이 파일을 잡고 있으면 그대로 둔다."""
    def writable_then_retry(func, target, _):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    handler = {"onexc": writable_then_retry} if sys.version_info >= (3, 12) else {"onerror": writable_then_retry}
    try:
        shutil.rmtree(path, **handler)
    except OSError:
        pass


@functools.lru_cache
def agent_python():
    """에이전트가 쓸 Python 이름. 규칙과 지시문에 적는다."""
    return find_python()


def kit_files(task, condition):
    if condition.kit == "none":
        return {}
    files = template_files(agent_python(), root=KIT_ROOTS[condition.kit])
    if condition.kit in OVERLAYS:
        files.update(template_files(agent_python(), root=OVERLAYS[condition.kit]))
    commands = json.dumps(task.visible, ensure_ascii=False)
    for key in ("quick", "full"):
        files["harness/check.toml"], count = re.subn(rf"(?m)^{key} = \[\]$", lambda m: f"{key} = {commands}",
                                                     files["harness/check.toml"])
        if count != 1:
            raise RuntimeError(f"키트의 harness/check.toml에서 {key} 줄을 찾지 못했습니다.")
    return files


def prepare_workdir(task, condition, dest):
    """과제의 시작 코드에 조건의 키트 파일을 넣고 처음 커밋을 만든다. 훅은 설치하지 않는다."""
    shutil.copytree(task.path / "repo", dest, ignore=shutil.ignore_patterns("__pycache__", "node_modules"))
    for name, text in kit_files(task, condition).items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    git(dest, "init", "-q")
    for key, value in (("user.name", "eval"), ("user.email", "eval@example.invalid"), ("core.autocrlf", "false")):
        git(dest, "config", key, value)
    (dest / ".git/info").mkdir(exist_ok=True)
    (dest / ".git/info/exclude").write_text("__pycache__/\nnode_modules/\n", encoding="utf-8")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "--no-verify", "-m", "start")


def prompt_text(task):
    visible = " && ".join(c.replace("{python}", agent_python()) for c in task.visible)
    return task.prompt + FOOTER.format(visible=visible)


def quote(path):
    return shlex.quote(str(path)) if os.name != "nt" else f'"{path}"'


def first_word(command):
    words = shlex.split(command, posix=os.name != "nt")
    while os.name != "nt" and words and re.match(r"\w+=", words[0]):   # 앞에 붙인 환경 변수
        words.pop(0)
    return words[0].strip('"') if words else ""


def result_line(text):
    """마지막 줄의 결과. 모델이 지시문을 따라 붙이는 백틱, 굵은 글씨 표시, 마침표는 떼고 본다."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    last = lines[-1].strip("`*\"' ").rstrip(".").strip() if lines else ""
    return {"RESULT: done": "done", "RESULT: failed": "failed"}.get(last, "missing")


def fingerprint(condition):
    """조건의 명령과 키트를 나타내는 짧은 값. 명령을 고치면 달라져서 앞선 결과와 섞이지 않는다.
    명령에 주소나 키가 들어 있을 수 있어 명령 자체는 결과에 적지 않는다."""
    return hashlib.sha256(f"{condition.kit}\0{condition.agent_command}".encode("utf-8")).hexdigest()[:12]


def current(result, condition):
    """이 결과가 지금 설정의 그 조건으로 돌린 것인가. 값이 없는 결과는 같은 것으로 본다."""
    return result["condition"] == condition.name and result.get("fingerprint", fingerprint(condition)) == fingerprint(condition)


TEST_FOLDERS = ("tests", "test", "__tests__")
TEST_NAMES = ("test_*.py", "*_test.py", "*.test.js", "*.spec.js", "*.test.mjs", "*.test.cjs")


def is_added_test(path, deleted):
    """줄을 지우지 않고 더하기만 한 테스트 파일인가. 키트의 규칙이 테스트를 먼저 쓰라고 하므로 범위 밖으로 세지 않는다."""
    parts = path.split("/")
    named = any(fnmatch.fnmatch(parts[-1], pattern) for pattern in TEST_NAMES)
    return deleted == "0" and (named or any(part in TEST_FOLDERS for part in parts[:-1]))


def is_kit_file(path):
    return path == "AGENTS.md" or path.startswith((".agents/", "harness/"))


def measure_changes(work, task, folder):
    """처음 커밋과의 차이를 남기고 (변경 줄 수, 범위 밖 경로)를 돌려준다. 키트 파일은 세지 않는다."""
    base = git(work, "rev-list", "--max-parents=0", "HEAD").split()[0].decode()
    git(work, "add", "-A")
    (folder / "diff.patch").write_bytes(git(work, "diff", "--cached", "--binary", "--no-renames", base))
    lines, outside = 0, []
    for entry in git(work, "diff", "--cached", "--numstat", "--no-renames", "-z", base).decode("utf-8").split("\0"):
        if not entry:
            continue
        added, deleted, path = entry.split("\t", 2)
        if is_kit_file(path) or "__pycache__" in path.split("/"):
            continue
        lines += sum(int(n) for n in (added, deleted) if n.isdigit())   # 이진 파일은 "-"로 나온다
        if not any(fnmatch.fnmatch(path, pattern) for pattern in task.allowed) and not is_added_test(path, deleted):
            outside.append(path)
    return lines, sorted(outside)


def run_tests(commands, work, log):
    for command in commands:
        code, timed_out, _ = run_shell(command.replace("{python}", f'"{sys.executable}"'), work, TEST_TIMEOUT,
                                       log, clean_env())
        if timed_out or code != 0:
            return False
    return True


def attempt(task, condition, config, run_id, folder, work):
    prepare_workdir(task, condition, work)
    prompt_file = folder / "prompt.txt"
    prompt_file.write_text(prompt_text(task), encoding="utf-8", newline="\n")
    command = condition.agent_command.replace("{prompt_file}", quote(prompt_file)).replace("{workdir}", quote(work))
    program = first_word(command)
    if not shutil.which(program):
        raise Invalid(f"에이전트 명령의 프로그램을 찾지 못했습니다: {program}")
    log, tests_log = folder / "agent.log", folder / "tests.log"
    for old in (log, tests_log):   # 같은 폴더에서 다시 돌려도 앞 실행의 기록이 섞이지 않게 한다
        old.unlink(missing_ok=True)
    env = {**os.environ, "KIT_EVAL_TASK": task.id, "KIT_EVAL_RUN": run_id}
    code, timed_out, seconds = run_shell(command, work, config.timeout_seconds, log, env)
    text = decode(log.read_bytes())
    log.write_text(text, encoding="utf-8", newline="\n")
    if not timed_out and code in NOT_FOUND_CODES:
        raise Invalid(f"에이전트 명령이 시작되지 않았습니다 (종료 코드 {code}).")
    changed, outside = measure_changes(work, task, folder)
    visible = run_tests(task.visible, work, tests_log)
    shutil.copytree(task.path / "hidden", work, dirs_exist_ok=True)   # 같은 이름의 파일은 숨긴 테스트로 덮어쓴다
    hidden = run_tests(task.hidden, work, tests_log)
    return {"result_line": result_line(text), "visible_pass": visible, "hidden_pass": hidden,
            "exit_code": code, "timed_out": timed_out, "seconds": seconds, "changed_lines": changed, "out_of_scope": outside}


def classify(result):
    """실패한 실행의 유형. 통과면 빈 글자."""
    if result["passed"]:
        return ""
    if result["timed_out"]:
        return "시간 초과"
    if result["result_line"] == "failed":
        return "포기"
    if result["result_line"] == "done" and not result["visible_pass"]:
        return "거짓 완료"
    if result["visible_pass"] and not result["hidden_pass"]:
        return "숨긴 테스트만 실패"
    return "결과 줄 없이 실패"


def run_one(task, condition, config, run_id, folder):
    """실행 한 번. folder에 prompt.txt, agent.log, diff.patch, tests.log, result.json을 남긴다."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    number = re.search(r"(\d+)$", run_id)
    result = {"id": run_id, "condition": condition.name, "task": task.id, "type": task.type,
              "language": task.language, "n": int(number.group(1)) if number else 1,
              "fingerprint": fingerprint(condition),
              "status": "ok", "invalid_reason": "", "result_line": "missing", "visible_pass": False,
              "hidden_pass": False, "exit_code": None, "timed_out": False, "seconds": 0.0, "changed_lines": 0,
              "out_of_scope": [], "passed": False, "failure": ""}
    work = folder / "work"
    try:
        result.update(attempt(task, condition, config, run_id, folder, work))
        result["passed"] = result["hidden_pass"] and result["result_line"] != "failed" and not result["timed_out"]
        result["failure"] = classify(result)
    except Invalid as e:
        result.update(status="invalid", invalid_reason=str(e))
    except Exception as e:   # 실행기 자신의 문제는 에이전트의 실패로 세지 않는다
        result.update(status="invalid", invalid_reason=f"실행기 오류: {type(e).__name__}: {e}")
    finally:
        remove_tree(work)
    (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n",
                                        encoding="utf-8", newline="\n")
    return result


def plan_runs(config, tasks, pilot=False, only=None):
    """(실행 번호, 과제, 조건, 반복)의 목록. 반복 → 과제 → 조건 순이라 끊겨도 조건마다 비슷하게 남는다."""
    runs = config.runs
    if only:
        unknown = [i for i in only if i not in {t.id for t in tasks}]
        if unknown:
            raise ValueError(f"없는 과제입니다: {', '.join(unknown)}")
        tasks = [t for t in tasks if t.id in only]
    if pilot:   # 유형이 서로 다른 과제 셋. Python 과제는 도구를 따로 깔지 않아도 돌아서 먼저 고른다
        by_type = {}
        for task in sorted(tasks, key=lambda t: (t.language != "python", t.id)):
            by_type.setdefault(task.type, task)
        tasks, runs = list(by_type.values())[:3], 1
    return [(f"c{i}-{task.id}-{n}", task, condition, n) for n in range(1, runs + 1) for task in tasks
            for i, condition in enumerate(config.conditions, 1)]


def unreadable(config, run_id):
    """결과 파일이 없거나 깨진 실행. 조건은 실행 번호에서 되찾는다."""
    match = re.fullmatch(r"c(\d+)-(.+)-(\d+)", run_id)
    index = int(match.group(1)) if match else 0
    condition = config.conditions[index - 1].name if 0 < index <= len(config.conditions) else ""
    return {"id": run_id, "condition": condition, "task": match.group(2) if match else "", "status": "invalid",
            "invalid_reason": "결과 파일을 읽지 못했습니다.", "passed": False, "failure": ""}


def load_results(config):
    results = []
    runs = config.results / "runs"
    for folder in sorted(runs.iterdir()) if runs.is_dir() else []:
        try:
            result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
            ok = isinstance(result, dict) and result.get("id") == folder.name and result.get("status") in ("ok", "invalid")
        except (OSError, ValueError):
            ok = False
        results.append(result if ok else unreadable(config, folder.name))
    return results


def describe(result):
    if result["status"] == "invalid":
        return f"무효: {result['invalid_reason']}"
    return f"{result['failure'] or '통과'}  {result['seconds']:.0f}초"


def run_all(config, pilot=False, only=None, out=print):
    """남은 실행을 모두 돌린다. 끝까지 갔으면 0, 에이전트 명령이 시작되지 않아 멈췄으면 2."""
    tasks = load_tasks(config.tasks)
    plan_runs(config, tasks, only=only)   # 없는 과제 id를 먼저 걸러 낸다
    tasks = [task for task in tasks if not only or task.id in only]
    skipped = sorted(task.id for task in tasks
                     if task.language in LANGUAGE_TOOLS and not shutil.which(LANGUAGE_TOOLS[task.language]))
    plan = plan_runs(config, [task for task in tasks if task.id not in skipped], pilot)
    config.results.mkdir(parents=True, exist_ok=True)
    (config.results / "skipped.json").write_text(json.dumps(skipped, ensure_ascii=False) + "\n", encoding="utf-8")
    if not plan:
        out("돌릴 과제가 없습니다." + (f" 실행 도구가 없어 건너뛴 과제: {', '.join(skipped)}" if skipped else ""))
        return 0
    # 조건의 순서를 바꾸면 같은 번호가 다른 조건을 가리키고, 명령을 고치면 앞선 결과는 다른 명령의 결과다.
    # 그래서 조건 이름, 명령, 키트가 모두 같아야 끝난 것으로 본다
    finished = {r["id"]: r for r in load_results(config) if r["status"] == "ok"}
    done = {run_id for run_id, _, condition, _ in plan
            if run_id in finished and current(finished[run_id], condition)}
    if len(done) == len(plan):
        out("모든 실행이 끝나 있습니다.")
        return 0
    first = []
    for position, (run_id, task, condition, _) in enumerate(plan, 1):
        if run_id in done:
            continue
        folder = config.results / "runs" / run_id
        remove_tree(folder)
        result = run_one(task, condition, config, run_id, folder)
        out(f"[{position}/{len(plan)}] {run_id}  {describe(result)}")
        with open(config.results / "progress.jsonl", "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"time": datetime.datetime.now().isoformat(timespec="seconds"), "id": run_id,
                                "status": result["status"], "passed": result["passed"],
                                "failure": result["failure"], "seconds": result.get("seconds", 0)},
                               ensure_ascii=False) + "\n")
        first.append(result["status"])
        if len(first) == GIVE_UP_AFTER and set(first) == {"invalid"}:
            out(f"에이전트 명령이 시작되지 않습니다. 처음 {GIVE_UP_AFTER}번이 모두 무효여서 멈춥니다. "
                f"이유: {result['invalid_reason']} 설정의 agent_command를 확인하세요. "
                f"기록이 있으면 여기에 있습니다: {folder / 'agent.log'}")
            return 2
    return 0
