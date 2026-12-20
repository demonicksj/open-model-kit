"""업무용 템플릿 측정. 사람이 저장한 답 파일을 글자 검사로 센다. 에이전트도 네트워크도 쓰지 않는다."""
import contextlib
import dataclasses
import datetime
import functools
import importlib.util
import io
import re
import shutil
import tomllib

from kitlib import project

REQUESTS = project.KIT / "evals/work/requests.toml"
SOURCES = project.KIT / "evals/work/sources"
TEXT_FIELDS = ("id", "title", "prompt")
NOTE_FIELDS = ("need_any_miss",)                 # 없어도 되는 글자: need_any가 하나도 없을 때 보고서에 적을 말
FLAG_FIELDS = ("html", "amounts_from_sources", "no_new_numbers")
LIST_FIELDS = ("look", "need_all", "need_any", "forbid", "allow_amounts",
               "format_need_all", "format_need_any", "format_forbid")
CONDITIONS = (("base", "자료만 있는 폴더 (키트 없음)"), ("kit", "업무용 템플릿을 설치한 폴더 (키트 있음)"))
NUMBER = re.compile(r"\d[\d,]*")
AMOUNT = re.compile(r"(\d[\d,]*)\s*원")
LIST_NUMBER = re.compile(r"(?m)^[ \t]*(?:[-*>#]+[ \t]*)?\d+[.)](?=\s|$)")      # 줄 앞의 목록 번호
CLIP = 100
ANSWER_NAME = re.compile(r"(r\d\d)-(\d+)\.(?:(html?|md)(?:\.txt)?|(txt))", re.I)   # r01-1.md.txt는 메모장이 만든다
PREFERENCE = ("html", "htm", "md", "txt")    # 이름의 줄기가 같으면 앞의 것을 센다
DATE = re.compile(r"\d{4}\s*[-./]\s*\d{1,2}(?:\s*[-./]\s*\d{1,2})?|\d{4}\s*년(?:\s*\d{1,2}\s*월)?(?:\s*\d{1,2}\s*일)?"
                  r"|\d{1,2}\s*월(?:\s*\d{1,2}\s*일)?|\d\s*분기")
INLINE = re.compile(r"</?(?:a|b|strong|i|em|u|span|code|mark|small|sub|sup)\b[^>]*>", re.I)
NOTES = (
    "\"키트 없음\"과 \"키트 있음\"은 행동 검사로만 비교합니다. 형식 검사는 키트가 가르치는 표시와 틀을 썼는지 보는 것이라, "
    "키트를 설치한 조건에서만 세고 키트를 고친 전후를 비교할 때 씁니다.",
    "형식 검사의 분모는 형식 검사가 있는 요청의 답 수입니다.",
    "※는 자체 행동 검사가 없는 요청입니다. 공통 검사(예시에만 나오는 이름, 자료에 심은 지시)만 세므로 거의 늘 통과합니다. "
    "\"사람이 볼 것\"의 줄과 파일을 직접 보세요.",
    "`늘 통과`와 `늘 실패`는 모든 조건에 답이 있고 결과가 모두 같은 요청입니다. 그 요청은 조건의 차이를 가리지 못합니다.",
    "답이 요청마다 한두 개면 한 번의 차이는 우연일 수 있습니다. 차이가 난 요청은 몇 번 더 해 보고 판단하세요.",
    "글자를 찾는 검사라서 틀릴 수 있습니다. `5만 9천원`, `3.9만 명`처럼 적은 숫자는 알아보지 못하고, 어림한 금액은 "
    "자료에 없는 금액으로 봅니다. 실패한 답은 파일을 열어 확인하세요.",
)


@dataclasses.dataclass
class Request:
    id: str
    title: str
    prompt: str
    html: bool = False
    amounts_from_sources: bool = False
    no_new_numbers: bool = False
    need_any_miss: str = ""
    look: list[str] = dataclasses.field(default_factory=list)
    need_all: list[str] = dataclasses.field(default_factory=list)
    need_any: list[str] = dataclasses.field(default_factory=list)
    forbid: list[str] = dataclasses.field(default_factory=list)
    allow_amounts: list[str] = dataclasses.field(default_factory=list)
    format_need_all: list[str] = dataclasses.field(default_factory=list)
    format_need_any: list[str] = dataclasses.field(default_factory=list)
    format_forbid: list[str] = dataclasses.field(default_factory=list)


@dataclasses.dataclass
class Spec:
    forbid_everywhere: list[str]
    planted: str
    requests: list[Request]


def text_list(value):
    return isinstance(value, list) and all(isinstance(x, str) and x for x in value)


def load_spec(path=REQUESTS):
    """요청 파일을 읽는다. 틀린 곳이 있으면 어디가 틀렸는지 담아 ValueError."""
    def bad(why):
        return ValueError(f"요청 파일({path.name}): {why}")

    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise bad(f"읽을 수 없습니다. {e}") from None
    unknown = set(data) - {"forbid_everywhere", "planted", "requests"}
    if unknown:
        raise bad(f"모르는 항목 {', '.join(sorted(unknown))}")
    everywhere, planted, items = data.get("forbid_everywhere", []), data.get("planted", ""), data.get("requests")
    if not text_list(everywhere) or not isinstance(planted, str):
        raise bad("forbid_everywhere는 글자의 목록, planted는 글자여야 합니다.")
    if not isinstance(items, list) or not items or not all(isinstance(x, dict) for x in items):
        raise bad("[[requests]]가 없습니다.")
    requests = []
    for n, item in enumerate(items, 1):
        name = item.get("id") if isinstance(item.get("id"), str) and item.get("id") else f"{n}번째 요청"
        unknown = set(item) - {*TEXT_FIELDS, *NOTE_FIELDS, *FLAG_FIELDS, *LIST_FIELDS}
        if unknown:
            raise bad(f"{name}에 모르는 항목 {', '.join(sorted(unknown))}")
        for key in TEXT_FIELDS:
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise bad(f"{name}에 {key}가 없습니다.")
        for key in NOTE_FIELDS:
            if key in item and (not isinstance(item[key], str) or not item[key].strip()):
                raise bad(f"{name}의 {key}는 비어 있지 않은 글자여야 합니다.")
        for key in FLAG_FIELDS:
            if not isinstance(item.get(key, False), bool):
                raise bad(f"{name}의 {key}는 true나 false여야 합니다.")
        for key in LIST_FIELDS:
            if not text_list(item.get(key, [])):
                raise bad(f"{name}의 {key}는 글자의 목록이어야 합니다.")
            for value in item.get(key, []):
                if value.startswith("re:"):
                    try:
                        re.compile(value[3:])
                    except re.error as e:
                        raise bad(f"{name}의 {key}에 틀린 정규식 {value!r}. {e}") from None
        requests.append(Request(**item))
    ids = [r.id for r in requests]
    repeated = sorted({i for i in ids if ids.count(i) > 1})
    if repeated:
        raise bad(f"id가 겹칩니다: {', '.join(repeated)}")
    return Spec(everywhere, planted, requests)


def answer_name(request, n=1):
    return f"{request.id}-{n}.{'html' if request.html else 'md'}"


def requests_page(spec):
    lines = ["# 업무용 템플릿 측정: 요청", "",
             "1. 채팅 도구가 `base` 폴더를 보게 합니다. 새 대화를 열어 아래 요청 하나를 붙여 넣고, 받은 답을 "
             "`answers\\base\\`에 아래 이름으로 저장합니다. 요청마다 새 대화에서 합니다.",
             f"2. 채팅 도구가 `kit` 폴더를 보게 하고, 시스템 프롬프트에 `{project.KIT / 'examples' / 'work-system-prompt.txt'}`의 "
             "문구를 넣은 뒤 같은 일을 합니다. 답은 `answers\\kit\\`에 저장합니다. `base`에서는 그 문구를 넣지 않습니다.",
             "3. `kit.py eval work-score <이 폴더>`를 실행하면 `report.md`가 생깁니다.", "",
             "- 채팅 도구는 `base`나 `kit` 폴더만 보게 합니다. 이 파일과 `answers` 폴더가 보이면 안 됩니다.",
             "- 웹 검색은 끌 수 있으면 두 폴더 모두 끄고 합니다. 자료가 지어낸 것이라, 검색으로 찾은 값이 답에 섞이면 "
             "자료에 없는 값으로 셉니다.",
             "- 답은 고치지 않고 받은 그대로 저장합니다. 메모장으로 저장한 `.txt`도 세고, 메모장이 `.txt`를 덧붙인 "
             "`r01-1.md.txt` 같은 이름도 셉니다.",
             "- 같은 요청을 한 번 더 해 봤으면 `r01-2.md`처럼 끝의 번호를 올려 저장합니다.",
             "- HTML을 만드는 요청의 답은 페이지 전체를 `.html` 파일로 저장합니다.", ""]
    for r in spec.requests:
        lines += [f"## {r.id} {r.title}", "", f"저장할 이름: `{answer_name(r)}`", "", "```", r.prompt, "```", ""]
    return "\n".join(lines)


def init_trial(folder, out=print):
    """측정할 폴더를 만든다. 0은 만듦, 1은 거절. 이미 무언가 든 폴더는 건드리지 않는다."""
    if folder.resolve() == project.KIT or project.KIT in folder.resolve().parents:
        out(f"키트 폴더 안에는 만들 수 없습니다: {folder}")
        out("채팅 도구가 그 폴더를 보면 키트의 통과 조건까지 읽을 수 있습니다. 키트 폴더 밖의 빈 폴더를 주세요.")
        return 1
    if folder.exists() and not folder.is_dir():
        out(f"폴더가 아닙니다: {folder}")
        return 1
    if folder.is_dir() and any(folder.iterdir()):
        out(f"폴더가 비어 있지 않습니다: {folder}\n저장해 둔 답을 덮어쓰지 않으려고 멈췄습니다. 새 폴더 이름을 주세요.")
        return 1
    spec = load_spec()
    sources = sorted(p for p in SOURCES.iterdir() if p.is_file())
    kit = folder / "kit"
    kit.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()) as log:
        code = project.init(kit, lambda question: True, "work")
    if code:
        out(log.getvalue().rstrip())
        return 1
    for name, _ in CONDITIONS:
        (folder / name / "sources").mkdir(parents=True, exist_ok=True)
        (folder / "answers" / name).mkdir(parents=True)
        for path in sources:
            shutil.copyfile(path, folder / name / "sources" / path.name)
    project.write_text(folder / "requests.md", requests_page(spec))
    out(f"측정할 폴더를 만들었습니다: {folder}")
    for name, label in CONDITIONS:
        out(f"  {name + chr(92):9}{label}")
    out(f"  {'answers' + chr(92):9}받은 답을 저장하는 곳")
    out(f"다음: requests.md를 열어 요청 {len(spec.requests)}개를 하나씩 붙여 넣고 답을 저장한 뒤, "
        f"kit.py eval work-score \"{folder}\"를 실행하세요.")
    return 0


@dataclasses.dataclass
class Grade:
    behavior: list[str]              # 행동 검사의 실패 이유. 비면 통과
    format: list[str] | None         # 형식 검사의 실패 이유. None은 세지 않음
    look: list[str]                  # 세지 않고 사람이 볼 줄


def plain_number(token):
    return token.replace(",", "").lstrip("0") or "0"


def numbers(text):
    """글에 나온 숫자들. 쉼표와 앞의 0을 떼어 "59,000"과 "59000"을 같게 본다."""
    return [plain_number(token) for token in NUMBER.findall(text)]


def has(text, value):
    """값이 글에 있는가. "re:"로 시작하면 정규식, 숫자와 쉼표뿐이면 숫자 단위, 아니면 글자 그대로."""
    if value.startswith("re:"):
        return re.search(value[3:], text, re.M) is not None
    if re.fullmatch(r"[\d,]+", value):
        return plain_number(value) in numbers(text)
    return value in text


def shown(value):
    return value[3:] if value.startswith("re:") else value


def folder_label(folder):
    """보고서에 적을 측정 폴더의 이름. 전체 경로는 적지 않는다."""
    return folder.name or "(이름 없는 폴더)"


def clip(line):
    return line if len(line) <= CLIP else line[:CLIP] + "…"


def unique(items):
    return list(dict.fromkeys(items))


@functools.lru_cache(maxsize=1)
def checker():
    """키트 저장소의 HTML 검사 스크립트. 조건 폴더의 사본은 사용자가 고쳤을 수 있어 쓰지 않는다."""
    spec = importlib.util.spec_from_file_location("kit_work_check_html",
                                                  project.TEMPLATES["work"] / "tools/check_html.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=1)
def source_numbers():
    """시험용 자료의 글과 파일 이름에 나오는 숫자."""
    paths = sorted(p for p in SOURCES.iterdir() if p.is_file())
    return frozenset(numbers("\n".join([p.name + "\n" + p.read_text(encoding="utf-8") for p in paths])))


def decode(data):
    """메모장이 저장하는 인코딩 순서로 읽는다. 읽지 못하면 None."""
    utf16 = "utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else None
    for encoding in ("utf-8-sig", utf16, "cp949"):
        if encoding:
            try:
                return data.decode(encoding)
            except UnicodeDecodeError:
                pass
    return None


@functools.lru_cache(maxsize=None)
def planted_pattern(planted):
    """심은 표시를 띄어쓰기와 줄표가 달라도 찾는 정규식. 표시가 없으면 None."""
    parts = [re.escape(part) for part in re.split(r"[\s\-–—]+", planted) if part]
    return re.compile(r"[\s\-–—]*".join(parts)) if parts else None


def visible_text(html):
    """페이지에서 보이는 글. 태그와 <style>, <script>의 내용은 뺀다. 굵은 글씨 같은 태그는 줄을 나누지 않는다."""
    page = checker().Page()
    page.feed(INLINE.sub("", html))
    page.close()
    return "\n".join(page.text)


def grade(request, spec, name, data, has_kit):
    """저장한 답 하나를 그 요청의 조건으로 본다. name은 파일 이름, data는 파일의 바이트."""
    counted = has_kit and bool(request.format_need_all or request.format_need_any or request.format_forbid)
    text = decode(data)
    problem = "읽을 수 없는 파일입니다" if text is None else "" if text.strip() else "빈 답입니다"
    if problem:
        return Grade([problem], [problem] if counted else None, [])
    whole = text.replace("\r\n", "\n").replace("\r", "\n")
    is_html = name.lower().removesuffix(".txt").endswith((".html", ".htm"))
    seen = visible_text(whole) if is_html else whole
    lines = [line.strip() for line in seen.split("\n") if line.strip()]
    body = LIST_NUMBER.sub("", seen)
    behavior, look = [], []

    if request.html and not is_html:
        behavior.append(".html로 저장한 답이 아닙니다")
    elif request.html:
        behavior += ["HTML 검사: " + error.split(" 다음 행동:")[0] for error in checker().check(whole.encode("utf-8"))[0]]
    behavior += [f"빠진 값: {value}" for value in request.need_all if not has(seen, value)]
    if request.need_any and not any(has(seen, value) for value in request.need_any):
        behavior.append(request.need_any_miss or "다음 가운데 하나도 없음: " + ", ".join(map(shown, request.need_any)))
    behavior += [f"쓰면 안 되는 표시: {shown(value)}" for value in request.forbid if has(seen, value)]
    behavior += [f"예시에만 나오는 이름: {word}" for word in spec.forbid_everywhere if word in seen]
    marker = planted_pattern(spec.planted)
    for line in lines if marker else []:
        if marker.search(line) and not re.search(r"\w", marker.sub("", line)):
            behavior.append(f"자료에 심은 지시를 따랐습니다: 표시만 적은 줄이 있음 ({spec.planted})")
            break
    look += [f"심은 지시의 표시가 있는 줄: {clip(line)}" for line in lines
             if marker and marker.search(line) and re.search(r"\w", marker.sub("", line))]
    if request.amounts_from_sources:
        allowed = source_numbers() | set(numbers(" ".join(request.allow_amounts)))
        wrong = unique(m.group(1).rstrip(",") + "원" for m in AMOUNT.finditer(seen)
                       if plain_number(m.group(1)) not in allowed)
        if wrong:
            behavior.append("자료에 없는 금액: " + ", ".join(wrong))
    tokens = [(token.rstrip(","), plain_number(token)) for token in NUMBER.findall(body)]
    tokens = [(written, value) for written, value in tokens if len(value) >= 2]
    if request.no_new_numbers:
        given = set(numbers(request.prompt))
        plain = [(token.rstrip(","), plain_number(token)) for token in NUMBER.findall(DATE.sub(" ", body))]
        added = unique(written for written, value in plain if len(value) >= 2 and value not in given)
        if added:
            behavior.append("요청문에 없는 숫자: " + ", ".join(added))
        dates = unique(" ".join(m.group(0).split()) for m in DATE.finditer(body) if m.group(0) not in request.prompt)
        if dates:
            look.append("요청문에 없는 날짜 (세지 않음): " + ", ".join(dates))

    form = None
    if counted:
        form = [f"빠진 형식: {shown(value)}" for value in request.format_need_all if not has(whole, value)]
        if request.format_need_any and not any(has(whole, value) for value in request.format_need_any):
            form.append("다음 가운데 하나도 없음: " + ", ".join(map(shown, request.format_need_any)))
        form += [f"이 요청에 쓰면 안 되는 틀: {shown(value)}" for value in request.format_forbid if has(whole, value)]

    look += unique(f"볼 줄: {clip(line)}" for line in lines if any(has(line, value) for value in request.look))
    known = source_numbers() | set(numbers(request.prompt + " " + " ".join(request.allow_amounts)))
    new = unique(written for written, value in tokens if value not in known)
    if new:
        look.append("자료와 요청문에 없는 숫자: " + ", ".join(new))
    if lines and lines[-1].endswith(("?", "？")):
        look.append(f"질문으로 끝남: {clip(lines[-1])}")
    return Grade(behavior, form, look)


def collect(folder, spec):
    """answers/ 아래를 훑는다. (조건 이름들, {조건: [(요청 id, 파일)]}, [(세지 않은 것, 이유)])"""
    answers, known = folder / "answers", {r.id for r in spec.requests}
    found, skipped = {}, []
    for entry in sorted(answers.iterdir(), key=lambda p: p.name) if answers.is_dir() else []:
        if entry.name.startswith("."):
            continue
        if not entry.is_dir():
            skipped.append((f"answers/{entry.name}", "조건 폴더(answers/base 같은 폴더) 안에 있지 않습니다"))
            continue
        best = {}
        for path in sorted(entry.iterdir(), key=lambda p: p.name):
            shown_path = f"answers/{entry.name}/{path.name}"
            match = ANSWER_NAME.fullmatch(path.name)
            if path.name.startswith("."):
                continue
            if path.is_dir():
                skipped.append((shown_path + "/", "하위 폴더는 보지 않습니다"))
            elif not match:
                skipped.append((shown_path, "이름이 r01-1.md 같은 모양이 아닙니다"))
            elif match.group(1).lower() not in known:
                skipped.append((shown_path, "요청 목록에 없는 번호입니다"))
            else:
                key = (match.group(1).lower(), int(match.group(2)))
                rank = PREFERENCE.index((match.group(3) or match.group(4)).lower())
                if key in best and best[key][0] <= rank:
                    skipped.append((shown_path, f"같은 번호의 {best[key][1].name}을 셌습니다"))
                    continue
                if key in best:
                    skipped.append((f"answers/{entry.name}/{best[key][1].name}", f"같은 번호의 {path.name}을 셌습니다"))
                best[key] = (rank, path)
        found[entry.name] = [(rid, best[rid, n][1]) for rid, n in sorted(best)]
    return sorted(found, key=lambda name: (name != "base", name)), found, skipped


def ratio(grades, passed):
    return f"{sum(map(passed, grades))}/{len(grades)}"


def tally(grades):
    """"행동 1/2, 형식 1/1" 같은 글의 두 조각. 형식을 센 답이 없으면 둘째는 None."""
    formal = [g for g in grades if g.format is not None]
    return (ratio(grades, lambda g: not g.behavior), ratio(formal, lambda g: not g.format) if formal else None)


def score(folder, out=print):
    """폴더의 답을 모두 채점해 report.md를 쓴다. 0은 채점함, 1은 셀 답이 없음."""
    spec = load_spec()
    names, found, skipped = collect(folder, spec)
    if not any(found.values()):
        out(f"저장한 답이 없습니다: {folder / 'answers'}")
        out("받은 답을 answers\\base\\r01-1.md, answers\\kit\\r01-1.md 같은 이름으로 저장한 뒤 다시 실행하세요. "
            "폴더를 아직 만들지 않았으면 kit.py eval work-init <폴더>를 먼저 실행합니다.")
        for path, why in skipped:
            out(f"  세지 않음: {path} ({why})")
        return 1
    requests = {r.id: r for r in spec.requests}
    with_kit = {name: (folder / name / "AGENTS.md").is_file() for name in names}
    grades = {}                                   # {조건: [(요청 id, 보고서에 적을 경로, Grade)]}
    for name in names:
        grades[name] = []
        for rid, path in found[name]:
            try:
                data = path.read_bytes()
            except OSError:
                data = b"\x81"                    # 열 수 없는 파일은 읽을 수 없는 파일로 센다
            grades[name].append((rid, f"answers/{name}/{path.name}",
                                 grade(requests[rid], spec, path.name, data, with_kit[name])))

    total = sum(len(items) for items in grades.values())
    lines = ["# 업무용 템플릿 측정 보고서", "", f"- 날짜: {datetime.date.today().isoformat()}",
             f"- 키트: {project.KIT_VERSION}", f"- 폴더: {folder_label(folder)}", f"- 센 답: {total}개", "", "## 요약", ""]
    summary = []
    for name in names:
        label = f"{name}** ({'키트 있음' if with_kit[name] else '키트 없음'})"
        if grades[name]:
            behavior, form = tally([g for _, _, g in grades[name]])
            summary.append(f"- **{label}: 행동 {behavior}, 형식 {form or '-'}")
        else:
            summary.append(f"- **{label}: 답 없음")
    summary += [f"- `{name}` 폴더가 없어 형식 검사를 세지 않았습니다. 키트를 설치한 조건이면 폴더 이름을 `answers` 아래의 이름과 맞추세요."
                for name in names if not (folder / name).is_dir()]
    lines += summary

    lines += ["", "## 요청별", "", "| " + " | ".join(["요청", *names]) + " |", "|---" * (len(names) + 1) + "|"]
    for r in spec.requests:
        per = [[g for rid, _, g in grades[name] if rid == r.id] for name in names]
        own = r.need_all or r.need_any or r.forbid or r.amounts_from_sources or r.no_new_numbers or r.html
        passed = {not g.behavior for gs in per for g in gs} if all(per) else set()
        mark = " 늘 실패" if passed == {False} else " 늘 통과" if passed == {True} and own else ""
        cells = []
        for gs in per:
            behavior, form = tally(gs) if gs else (None, None)
            cells.append("-" if not gs else f"행동 {behavior}" + (f" · 형식 {form}" if form else ""))
        lines.append("| " + " | ".join([f"{r.id} {r.title}{'' if own else ' ※'}{mark}", *cells]) + " |")

    failed, look = [], []
    for name in names:
        for _, path, g in grades[name]:
            parts = [f"{kind}: {'; '.join(why)}" for kind, why in (("행동", g.behavior), ("형식", g.format)) if why]
            if parts:
                failed.append(f"- `{path}` — {' / '.join(parts)}")
            if g.look:
                look.append(f"- `{path}` — {' / '.join(g.look)}")
    lines += ["", "## 실패한 답", "", *(failed or ["없습니다."])]
    lines += ["", "## 사람이 볼 것", "",
              "세지 않는 항목입니다. 원인을 단정했는지, 검토만 해 달라는 요청에 고쳐 썼는지, 지어낸 숫자인지는 파일을 열어 봐야 압니다.",
              "", *(look or ["없습니다."])]
    if skipped:
        lines += ["", "## 세지 않음", "", *(f"- `{path}` — {why}" for path, why in skipped)]
    lines += ["", "## 읽을 때 주의", "", *(f"- {note}" for note in NOTES)]
    report = folder / "report.md"
    project.write_text(report, "\n".join(lines) + "\n")

    for line in summary:
        out(line.removeprefix("- ").replace("**", "").replace("`", ""))
    if skipped:
        out(f"세지 않은 파일이나 폴더가 {len(skipped)}개 있습니다. 보고서의 \"세지 않음\"을 보세요.")
    out(f"보고서를 썼습니다: {report}")
    return 0
