"""프로젝트 검사: python harness/check.py [quick|full]

종료 코드: 0 통과, 1 실패, 2 설정 필요.
느린 VDI에서도 빨리 뜨도록 무거운 표준 모듈은 쓰는 함수 안에서 불러온다.
"""
import os
import subprocess
import sys
import time

try:
    import tomllib
except ImportError:
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(f"Python 3.11 이상이 필요합니다. 지금 버전: {sys.version.split()[0]}")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = "harness/check.toml"
ALWAYS_PROTECTED = [CONFIG, "harness/check.py"]  # 보호 목록을 비워 빠져나가지 못하게 한다
TEST_FILE = r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$"
SKIP_MARK = (r"unittest\.skip|\.skipTest\(|expectedFailure|pytest\.(mark\.)?(skip|xfail)"
             r"|\b(it|test|describe)\.(skip|todo|only)\(|\bx(it|describe|test)\(|\b(skip|only):\s*true|#\[ignore")
TAIL_LINES, TAIL_CHARS, TAIL_BYTES = 40, 4000, 200_000
NEXT_ACTION = ("다음 행동: fix-failure 스킬을 읽고 원인을 고친 뒤 같은 명령을 다시 실행하세요. "
               "통과하기 전에는 완료라고 하지 마세요.")


class ConfigError(Exception):
    pass


class Config:
    def __init__(self, quick, full, timeout_seconds, protected):
        self.quick = quick
        self.full = full
        self.timeout_seconds = timeout_seconds
        self.protected = protected


class Failure:
    def __init__(self, command, output, timed_out):
        self.command = command
        self.output = output
        self.timed_out = timed_out


class Change:
    def __init__(self, status, old, new):
        self.status = status  # git의 상태 글자: A, C, D, M, R, T, U
        self.old = old
        self.new = new
        self.patch = ""


def load_config(path):
    try:
        with open(path, encoding="utf-8-sig") as f:  # Windows 편집기가 붙이는 BOM을 허용한다
            data = tomllib.loads(f.read())
    except FileNotFoundError:
        raise ConfigError(f"{CONFIG} 파일이 없습니다.") from None
    except (OSError, ValueError) as e:  # TOML 문법 오류와 잘못된 글자는 ValueError
        raise ConfigError(f"{CONFIG} 파일을 읽을 수 없습니다: {e}") from None

    def strings(key, default):
        value = data.get(key, default)
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ConfigError(f"{CONFIG}의 {key}는 문자열 목록이어야 합니다.")
        return value

    timeout = data.get("timeout_seconds", 240)
    if type(timeout) is not int or timeout <= 0:
        raise ConfigError(f"{CONFIG}의 timeout_seconds는 0보다 큰 정수여야 합니다.")
    return Config(strings("quick", []), strings("full", []), timeout, strings("protected", ["harness/"]))


def project_python(root):
    """프로젝트의 가상 환경이 있으면 그 Python, 없으면 지금 도는 Python."""
    for parts in (("Scripts", "python.exe"), ("bin", "python")):
        path = os.path.join(root, ".venv", *parts)
        if os.path.isfile(path):
            return path
    return sys.executable


def decode(data):
    """Windows 명령의 오류 문구는 CP949로 나와 UTF-8 출력과 섞이므로 줄마다 판단한다."""
    def line(raw):
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp949", errors="replace")
    return "\n".join(line(raw) for raw in data.split(b"\n"))


def read_tail(f):
    """출력의 끝부분. 앞을 잘랐으면 그렇다고 적는다."""
    size = f.seek(0, os.SEEK_END)
    f.seek(max(0, size - TAIL_BYTES))
    data = f.read()
    if size > TAIL_BYTES:  # 글자 중간에서 잘렸을 수 있으므로 첫 줄은 버린다
        rest = data[data.find(b"\n") + 1:]
        data = rest if rest.strip() else data
    lines = decode(data).replace("\r\n", "\n").strip().split("\n")
    text = "\n".join(lines[-TAIL_LINES:])
    if size > TAIL_BYTES or len(text) > TAIL_CHARS:
        note = "앞부분 생략"
    elif len(lines) > TAIL_LINES:
        note = f"앞부분 {len(lines) - TAIL_LINES}줄 생략"
    else:
        return text
    return f"({note}. 처음 원인을 보려면 실패한 명령을 직접 실행하세요)\n{text[-TAIL_CHARS:]}"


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


def run_commands(commands, root, timeout_seconds):
    """차례로 돌리고 첫 실패에서 멈춘다. 제한 시간은 모든 명령의 합계다."""
    import tempfile
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["PYTHONIOENCODING"] = "utf-8"  # PYTHONUTF8은 encoding을 빠뜨린 open()을 가린다
    python = f'"{project_python(root)}"'
    deadline = time.monotonic() + timeout_seconds
    times = []
    for command in commands:
        started = time.monotonic()
        # 파이프로 받으면 명령이 남긴 백그라운드 프로세스가 끝날 때까지 멈춘다.
        runnable = command.replace("{python}", python)
        with tempfile.TemporaryFile() as out:
            process = subprocess.Popen(runnable, shell=True, cwd=root, env=env,
                                       stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                       start_new_session=os.name != "nt")
            timed_out = False
            try:
                process.wait(max(0, deadline - started))
            except subprocess.TimeoutExpired:
                timed_out = True
                kill_tree(process)
            times.append((command, time.monotonic() - started))
            if timed_out or process.returncode != 0:
                return times, Failure(runnable, read_tail(out), timed_out)
    return times, None


def git_diff(root, *args):
    """git diff의 출력. git이 없거나 저장소가 아니면 None."""
    # 커밋 훅에서는 git이 준 인덱스(GIT_INDEX_FILE)를 봐야 한다. GIT_DIR이 있으면 하위 폴더를
    # 저장소의 최상위로 잘못 보므로 빼고, 폴더 위치로 저장소를 찾게 한다.
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("GIT_DIR", "GIT_WORK_TREE")}
    try:
        result = subprocess.run(["git", "-c", "core.quotePath=false", "diff", "-z", "--relative", *args],
                                cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True)
    except OSError:
        return None
    return result.stdout.decode("utf-8", errors="replace") if result.returncode == 0 else None


def read_changes(root, staged=False):
    """HEAD와 작업 폴더(staged면 커밋될 내용)의 차이. git을 한 번만 띄워 목록과 패치를 함께 읽는다."""
    output = git_diff(root, "--raw", "-p", "-M", "--no-color", "--no-ext-diff", "--cached" if staged else "HEAD")
    if not output:
        return output if output is None else []
    raw, _, patch = output.partition("\0\0")
    fields = iter(raw.rstrip("\0").split("\0"))
    changes = []
    for info in fields:
        status = info.split()[-1][0]
        old = next(fields)
        changes.append(Change(status, old, next(fields) if status in "RC" else old))

    import re
    patches = re.split(r"(?m)^(?=diff --git )", patch)[1:]
    if len(patches) == len(changes):
        for change, text in zip(changes, patches):
            change.patch = text
    return changes


def guard_findings(changes, protected):
    """(오류, 경고). 새로 만든 파일은 보호 경로에 있어도 괜찮다."""
    import re

    def is_protected(path):
        return any(path.startswith(p) if p.endswith("/") else path == p
                   for p in [*protected, *ALWAYS_PROTECTED])

    errors, warnings, skips = [], [], 0
    for change in changes:
        if change.status not in "AC" and is_protected(change.old):
            errors.append(f"보호된 파일이 바뀌었습니다: {change.old}")
        was_test = re.search(TEST_FILE, change.old)
        still_test = change.status != "D" and re.search(TEST_FILE, change.new)
        if was_test and not still_test:
            warnings.append(f"테스트 파일이 지워졌습니다: {change.old}")
        if still_test:
            for line in change.patch.partition("\n@@")[2].splitlines():
                if line[:1] in ("+", "-") and re.search(SKIP_MARK, line):
                    skips += 1 if line[0] == "+" else -1
    if skips > 0:
        warnings.append(f"건너뛰는 테스트가 {skips}개 늘었습니다")
    return errors, warnings


def report(times, failure, timeout_seconds):
    for command, seconds in times:
        print(f"  {seconds:.1f}초  {command}")
    if failure is None:
        print(f"통과 (합계 {sum(s for _, s in times):.1f}초)")
        return 0
    print(f"실패한 명령: {failure.command}")
    if failure.timed_out:
        print(f"시간 초과: 전체 제한 시간 {timeout_seconds}초를 넘어 중단했습니다.")
    print(failure.output or "(출력 없음)")
    print(NEXT_ACTION)
    return 1


def check_commit(root):
    """커밋될 내용의 변경 목록과, 검사한 파일과 커밋될 파일이 다른 경우의 오류."""
    staged = read_changes(root, staged=True)
    unstaged = git_diff(root, "--name-only", "--ignore-submodules=dirty")
    if staged is None or unstaged is None:
        return [], ["git에서 커밋할 내용을 읽지 못했습니다."]
    names = {change.new for change in staged}
    errors = []
    for name in filter(None, unstaged.split("\0")):
        if name in names:
            errors.append(f"커밋할 내용과 작업 폴더의 내용이 다릅니다: {name}")
        else:  # 커밋하지 않더라도 검사 설정이 바뀌어 있으면 검사 결과를 믿을 수 없다
            staged.append(Change("M", name, name))
    if errors:
        errors.append("다음 행동: 위 파일을 git add로 다시 담고 커밋하세요. 일부만 커밋하려는 사람은 "
                      "git stash push --keep-index로 나머지를 잠시 치우세요.")
    return staged, errors


def main(argv):
    """commit은 커밋 훅이 쓰는 모드로, full과 같은 명령을 돌리되 커밋될 내용을 기준으로 본다."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    mode = argv[0] if argv else "full"
    if mode not in ("quick", "full", "commit") or len(argv) > 1:
        print("사용법: python harness/check.py [quick|full]")
        return 1
    try:
        config = load_config(os.path.join(ROOT, CONFIG))
    except ConfigError as e:
        print(f"검사 설정 오류: {e}\n다음 행동: 방금 직접 바꿨다면 원래대로 되돌리고, 아니면 사용자에게 알리세요.")
        return 1
    warnings = []
    if mode != "quick":
        changes, stale = check_commit(ROOT) if mode == "commit" else (read_changes(ROOT) or [], [])
        errors, warnings = guard_findings(changes, config.protected)
        if errors and os.environ.get("KIT_ALLOW_PROTECTED") != "1":
            print("\n".join(errors))
            print("다음 행동: 방금 직접 고친 파일이면 원래대로 되돌리세요. 직접 고치지 않았다면 건드리지 말고 "
                  "사용자에게 알리세요. 사람이 일부러 고쳤다면 환경 변수 KIT_ALLOW_PROTECTED=1을 주고 실행합니다.")
            return 1
        if stale:
            print("\n".join(stale))
            return 1
    key = "quick" if mode == "quick" else "full"
    commands = getattr(config, key)
    if not commands:
        print(f"설정 필요: {CONFIG}의 {key}에 검사 명령이 없습니다. 사용자에게 채워 달라고 알리세요.")
        return 2
    times, failure = run_commands(commands, ROOT, config.timeout_seconds)
    code = report(times, failure, config.timeout_seconds)
    for warning in warnings:
        print(f"경고: {warning}")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
