"""평가 결과(result.json)를 마크다운 보고서로 만든다. 실행기를 돌리지 않고 결과만 읽는다."""
import datetime
import json
import math
import random
import re
import statistics
import subprocess

from kitlib.evals import KIT, TYPES, current, load_results
from kitlib.project import KIT_VERSION

FAILURES = ("거짓 완료", "포기", "시간 초과", "숨긴 테스트만 실패", "결과 줄 없이 실패")
LANGUAGES = (("python", "Python"), ("javascript", "JavaScript"))
Z_LIMIT = 1.96        # 두 통과율의 차이가 우연으로 볼 수 있는 범위(5% 수준)를 넘는지 보는 값
LOW_BELOW = 20        # 조건의 전체 통과율보다 이 %p 넘게 낮으면 표시한다
NOTES = (
    "\"차이를 가릴 수 없음\"은 그 실행 수로는 우연과 구별되지 않는 차이입니다. 조건마다 36회이고 통과율이 절반 근처이면 25%p쯤 벌어져야 표시가 빠집니다.",
    "같은 과제를 되풀이한 실행은 결과가 서로 닮습니다. 그래서 표시가 없는 차이도 실제로는 덜 확실합니다.",
    "유형에 과제가 하나뿐이면 그 유형의 값은 과제 하나의 결과입니다.",
    "스킬이 도구 안에서 실제로 읽혔는지는 확인하지 못합니다.",
    "에이전트가 과제 폴더 밖의 파일을 읽는 것은 막지 못합니다.",
    "토큰은 기록하지 않습니다.",
)


def percent(runs):
    """통과율(%). 실행이 없으면 None."""
    return 100 * sum(r["passed"] for r in runs) / len(runs) if runs else None


def cell(runs, overall=None):
    if not runs:
        return "-"
    text = f"{sum(r['passed'] for r in runs)}/{len(runs)} ({round(percent(runs))}%)"
    return text + " 낮음" if overall is not None and percent(runs) < overall - LOW_BELOW else text


def table(first, names, rows):
    """rows는 (줄 이름, 칸들)의 목록."""
    if not rows:
        return ["결과가 없습니다."]
    return ["| " + " | ".join([first, *names]) + " |", "|---" * (len(names) + 1) + "|",
            *("| " + " | ".join([label, *cells]) + " |" for label, cells in rows)]


def distinguishable(before, after):
    """두 조건의 통과율 차이가 실행 수에 비해 충분히 큰가 (두 비율의 차이 검정, 실행을 서로 독립으로 봄)."""
    n1, n2 = len(before), len(after)
    p1, p2 = (sum(r["passed"] for r in runs) / len(runs) for runs in (before, after))
    pooled = (p1 * n1 + p2 * n2) / (n1 + n2)
    spread = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    return spread > 0 and abs(p2 - p1) / spread >= Z_LIMIT


SECRET_OPTION = (r"(?i)((?:api[-_]?key|key|token|secret|passw(?:or)?d|authorization|bearer)\w*)"
                 r"(\s*[=:]\s*|\s+)(\"[^\"]*\"|'[^']*'|[^\s\"']+)")


def hide_addresses(command):
    """보고서에 옮기는 명령에서 주소와, 키처럼 보이는 옵션의 값을 가린다. 넘치게 가려도 해가 없다."""
    command = re.sub(r"(?i)https?://[^\s\"']+", "<주소>", command)
    command = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "<주소>", command)
    return re.sub(SECRET_OPTION, r"\1\2<가림>", command)


def build_report(config, results, skipped, meta):
    names = [c.name for c in config.conditions]
    by_name = {c.name: c for c in config.conditions}
    changed = sum(r["condition"] in by_name and not current(r, by_name[r["condition"]]) for r in results)
    results = [r for r in results if r["condition"] not in by_name or current(r, by_name[r["condition"]])]
    valid = {n: sorted((r for r in results if r["condition"] == n and r["status"] == "ok"), key=lambda r: r["id"])
             for n in names}
    invalid = {n: sum(r["condition"] == n and r["status"] != "ok" for r in results) for n in names}
    everything = [r for n in names for r in valid[n]]
    stale = sum(r["condition"] not in names for r in results)
    commit = f" (커밋 {meta['kit_commit']})" if meta["kit_commit"] else ""
    out = ["# 평가 보고서", "", f"- 날짜: {meta['date']}", f"- 키트: {meta['kit_version']}{commit}",
           f"- 반복: 과제마다 조건별 {config.runs}회",
           f"- 실행: 유효 {len(everything)}, 무효 {sum(invalid.values())}", "- 조건:"]
    out += [f"  - {c.name} (kit = {c.kit}): `{hide_addresses(c.agent_command)}`" for c in config.conditions]

    out += ["", "## 요약", ""]
    for n in names:
        runs = valid[n]
        middle = (f"시간 중앙값 {statistics.median(r['seconds'] for r in runs):.0f}초, "
                  f"변경 줄 수 중앙값 {statistics.median(r['changed_lines'] for r in runs):g}줄, ") if runs else ""
        out.append(f"- **{n}**: 통과 {cell(runs)}, {middle}무효 {invalid[n]}, "
                   f"결과 줄 없음 {sum(r['result_line'] == 'missing' for r in runs)}")
    if len(names) > 1:
        out.append("")
    for before, after in zip(names, names[1:]):
        if not valid[before] or not valid[after]:
            out.append(f"- {after} − {before}: 비교할 수 없음")
            continue
        gap = round(percent(valid[after]) - percent(valid[before]))
        out.append(f"- {after} − {before}: {gap:+d}%p"
                   + ("" if distinguishable(valid[before], valid[after]) else " (차이를 가릴 수 없음)"))

    for heading, key, labels in (("유형별 통과율", "type", [(t, t) for t in TYPES]),
                                 ("언어별 통과율", "language", LANGUAGES)):
        rows = [(label, [cell([r for r in valid[n] if r[key] == value], percent(valid[n])) for n in names])
                for value, label in labels if any(r[key] == value for r in everything)]
        out += ["", f"## {heading}", "", *table(heading[:2], names, rows)]

    rows = []
    for task in sorted({r["task"] for r in everything}):
        runs = [[r for r in valid[n] if r["task"] == task] for n in names]
        rates = {percent(x) for x in runs} if all(runs) else set()     # 조건 하나라도 실행이 없으면 붙이지 않는다
        mark = " 늘 통과" if rates == {100} else " 늘 실패" if rates == {0} else ""
        rows.append((task + mark, [cell(x) for x in runs]))
    out += ["", "## 과제별 통과율", "", *table("과제", names, rows)]

    out += ["", "## 실패 유형", ""]
    out += table("실패 유형", names, [(f, [str(sum(r["failure"] == f for r in valid[n])) for n in names])
                                  for f in FAILURES] if everything else [])
    for label, test in (("범위 밖 수정이 있었던 실행", lambda r: bool(r["out_of_scope"])),
                        ("에이전트가 오류 코드로 끝난 실행", lambda r: r.get("exit_code") not in (None, 0)),
                        ("아무것도 바꾸지 않은 실행", lambda r: r["changed_lines"] == 0)):
        out += ["", f"{label}: " + ", ".join(f"{n} {sum(test(r) for r in valid[n])}" for n in names)]

    out += ["", "## 사람이 직접 볼 실행", "",
            "통과한 실행도 가정을 제대로 적었는지, 요청하지 않은 것을 고치지 않았는지는 사람이 봐야 압니다. "
            "조건과 유형마다 하나씩 골랐습니다. 폴더는 이 보고서 옆에 있습니다.", ""]
    rng = random.Random(config.seed)
    picks = []
    for n in names:
        for kind in TYPES:
            passed = [r["id"] for r in valid[n] if r["type"] == kind and r["passed"]]
            if passed:
                run_id = rng.choice(passed)
                picks.append(f"- {n} / {kind}: {run_id} (`runs/{run_id}`)")
    out += picks or ["통과한 실행이 없습니다."]

    out += ["", "## 읽을 때 주의", "", *(f"- {note}" for note in NOTES)]
    if skipped:
        out.append(f"- 실행 도구가 없어 건너뛴 과제: {', '.join(skipped)}")
    if changed:
        out.append(f"- 명령이나 키트가 바뀌기 전의 결과 {changed}개는 넣지 않았습니다.")
    if stale:
        out.append(f"- 설정에 없는 조건의 결과 {stale}개는 넣지 않았습니다.")
    return "\n".join(out) + "\n"


def kit_commit():
    if not (KIT / ".git").exists():
        return ""
    try:
        result = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=KIT, stdin=subprocess.DEVNULL,
                                capture_output=True, encoding="utf-8", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def write_report(config):
    try:
        skipped = json.loads((config.results / "skipped.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        skipped = []
    meta = {"date": datetime.date.today().isoformat(), "kit_version": KIT_VERSION, "kit_commit": kit_commit()}
    config.results.mkdir(parents=True, exist_ok=True)
    path = config.results / "report.md"
    path.write_text(build_report(config, load_results(config), skipped, meta), encoding="utf-8", newline="\n")
    return path
