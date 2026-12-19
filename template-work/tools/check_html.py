"""만든 HTML 페이지를 검사한다: python tools/check_html.py <파일> [<파일> ...]

인터넷 주소에서 불러오는 것이 없는지, 한글이 깨지지 않는지, 태그의 짝이 맞는지를 본다.
같은 폴더의 다른 파일을 불러오는 것, 폼 전송, 스크립트가 보내는 요청은 보지 않는다.
보기 좋은지와 내용이 맞는지는 보지 않는다. 그것은 브라우저에서 사람이 확인한다.
"""
import sys

if sys.version_info < (3, 11):
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(f"Python 3.11 이상이 필요합니다. 지금 버전: {sys.version.split()[0]}")

import re
from html.parser import HTMLParser
from pathlib import Path

# 닫는 태그가 없는 요소와, 닫는 태그를 생략해도 되는 요소는 짝을 보지 않는다.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
OPTIONAL = {"html", "head", "body", "p", "li", "dt", "dd", "tr", "td", "th", "thead", "tbody", "tfoot",
            "colgroup", "caption", "option", "optgroup", "rp", "rt"}
# 페이지를 열 때 주소를 불러오는 속성. a의 href는 눌러야 가는 링크라서 넣지 않는다.
LOADING = {"script": ("src",), "img": ("src", "srcset"), "iframe": ("src",), "video": ("src", "poster"),
           "audio": ("src",), "source": ("src", "srcset"), "embed": ("src",), "track": ("src",),
           "input": ("src",), "link": ("href",), "object": ("data",),
           "image": ("href", "xlink:href"), "use": ("href", "xlink:href"), "feimage": ("href", "xlink:href")}
FOREIGN = {"svg", "math"}                 # 이 안에서는 <rect/>처럼 스스로 닫아도 된다
EXTERNAL = re.compile(r"\s*(https?:)?//", re.I)
CSS_URL = re.compile(r"url\(\s*['\"]?\s*((?:https?:)?//[^'\")\s]+)", re.I)
CSS_IMPORT = re.compile(r"@import\s+['\"]\s*((?:https?:)?//[^'\"]+)", re.I)
PLACEHOLDER = re.compile(r"lorem ipsum|TODO|(?<![0-9])(?:00|xx|XX)[가-힣]|○○", re.I)
SCRIPT_URL = re.compile(r"https?://(?!www\.w3\.org/)", re.I)
TAG_LIMIT = 10

FIX_LOAD = "다음 행동: 파일 안에 넣거나 빼세요. CSS와 스크립트는 <style>, <script> 안에 쓰고 그림은 SVG로 그립니다."


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.errors, self.tag_errors = [], []
        self.stack = []                       # (태그, 줄)
        self.slashed = set()                  # <div/>처럼 쓴 HTML 요소의 (태그, 줄)
        self.charset = self.html_seen = self.lang = False
        self.title, self.in_title = None, False
        self.inside = None                    # script 또는 style 안인지
        self.text = []
        self.links = 0
        self.script_lines = []

    def line(self):
        return self.getpos()[0]

    def external(self, tag, attr, value):
        self.errors.append(f"{self.line()}번째 줄: 외부 주소를 불러옵니다 (<{tag}>의 {attr}: {value.strip()[:80]}). {FIX_LOAD}")

    def look_at(self, tag, attrs):
        attrs = {name: value or "" for name, value in attrs}
        if tag == "html":
            self.html_seen, self.lang = True, bool(attrs.get("lang", "").strip())
        if tag == "meta":
            declared = attrs.get("charset", "") + " " + attrs.get("content", "")
            if re.search(r"utf-?8", declared, re.I) and ("charset" in attrs or "charset" in attrs.get("content", "").lower()):
                self.charset = True
        for name in LOADING.get(tag, ()):
            for value in attrs.get(name, "").split(",") if name == "srcset" else [attrs.get(name, "")]:
                if EXTERNAL.match(value):
                    self.external(tag, name, value)
        for url in CSS_URL.findall(attrs.get("style", "")):
            self.external(tag, "style", url)
        if tag == "a" and EXTERNAL.match(attrs.get("href", "")):
            self.links += 1

    def handle_starttag(self, tag, attrs):
        self.look_at(tag, attrs)
        if tag == "title":
            self.in_title, self.title = True, self.title or ""
        if tag in ("script", "style"):
            self.inside = tag
        if tag not in VOID and tag not in OPTIONAL:
            self.stack.append((tag, self.line()))

    def handle_startendtag(self, tag, attrs):     # <rect/>처럼 스스로 닫는 태그
        if tag in VOID or tag in FOREIGN or any(name in FOREIGN for name, _ in self.stack):
            self.look_at(tag, attrs)
            return
        # 브라우저는 HTML 요소의 />를 무시하고 여는 태그로 읽는다.
        self.slashed.add((tag, self.line()))
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in ("script", "style"):
            self.inside = None
        if tag in VOID or tag in OPTIONAL:
            return
        names = [name for name, _ in self.stack]
        if tag not in names:
            self.tag_errors.append(f"{self.line()}번째 줄: 짝이 없는 닫는 태그 </{tag}>가 있습니다. "
                                   "다음 행동: 지우거나 여는 태그를 넣으세요.")
            return
        while self.stack:
            name, line = self.stack.pop()
            if name == tag:
                break
            self.unclosed(name, line)

    def unclosed(self, name, line):
        why = f" <{name} ... />로 써도 HTML에서는 닫히지 않습니다." if (name, line) in self.slashed else ""
        self.tag_errors.append(f"{line}번째 줄의 <{name}> 태그가 닫히지 않았습니다.{why} "
                               f"다음 행동: 짝이 되는 </{name}>를 넣으세요.")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        if self.inside == "style":
            for url in CSS_URL.findall(data) + CSS_IMPORT.findall(data):
                self.external("style", "CSS", url)
        elif self.inside == "script":
            if SCRIPT_URL.search(data):
                self.script_lines.append(self.line())
        else:
            self.text.append(data)

    def finish(self):
        self.close()
        for name, line in reversed(self.stack):
            self.unclosed(name, line)
        extra = len(self.tag_errors) - TAG_LIMIT
        if extra > 0:
            self.tag_errors[TAG_LIMIT:] = [f"태그 문제가 {extra}건 더 있습니다. 앞의 것부터 고치고 다시 돌리세요."]
        if not self.charset:
            self.errors.insert(0, '<meta charset="utf-8">이 없습니다. 다음 행동: <head> 맨 앞에 넣으세요.')
        if not (self.title or "").strip():
            self.errors.insert(0, "내용이 있는 <title>이 없습니다. 다음 행동: <head>에 페이지 제목을 넣으세요.")
        return self.errors + self.tag_errors


def check(data):
    """(실패 목록, 알림 목록). 실패가 하나라도 있으면 페이지를 고쳐야 한다."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ["UTF-8로 읽을 수 없습니다. 다음 행동: 파일을 UTF-8로 다시 저장하세요."], []
    page = Page()
    page.feed(text)
    errors = page.finish()
    if text.lstrip().startswith("```"):
        errors.insert(0, "파일이 ```로 시작합니다. 대화에 쓰는 코드 블록 표시가 파일에 들어갔습니다. "
                         "다음 행동: 맨 앞의 ```html 줄과 맨 끝의 ``` 줄을 지우고 HTML만 남기세요.")
    notes = []
    lines = [str(n) for n, line in enumerate(text.splitlines(), 1) if "[확인 필요]" in line]
    count = text.count("[확인 필요]")
    if count:
        notes.append(f"[확인 필요] {count}곳이 남았습니다 (줄: {', '.join(lines)}). 내보내기 전에 값을 확인해 채우세요.")
    blanks = len(PLACEHOLDER.findall(" ".join(page.text)))
    if blanks:
        notes.append(f"채우지 않은 자리로 보이는 곳이 {blanks}곳 있습니다 (Lorem ipsum, TODO, 00건 같은 표시).")
    if page.html_seen and not page.lang:
        notes.append('<html>에 lang이 없습니다. <html lang="ko">로 쓰면 한글 줄바꿈과 읽어 주기가 맞게 됩니다.')
    if page.script_lines:
        where = ", ".join(map(str, page.script_lines))
        notes.append(f"스크립트 안에 외부 주소가 있습니다 (줄: {where}). 불러오는 것인지 직접 확인하세요.")
    if page.links:
        notes.append(f"다른 사이트로 가는 링크 {page.links}개가 있습니다. 눌러야 가는 링크라서 실패는 아닙니다.")
    return errors, notes


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] in ("-h", "--help"):
        print("사용법: python tools/check_html.py <파일> [<파일> ...]")
        return 2
    paths = [Path(name) for name in argv]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        print(f"파일이 없습니다: {', '.join(missing)}")
        return 2
    failed = False
    for path in paths:
        errors, notes = check(path.read_bytes())
        failed = failed or bool(errors)
        print(f"{'실패' if errors else '통과'}  {path}")
        for error in errors:
            print(f"  - {error}")
        for note in notes:
            print(f"  · {note}")
    if failed:
        print("페이지 전체를 다시 쓰지 말고 실패한 곳만 고친 뒤 이 검사를 다시 돌리세요.")
    else:
        print("구조만 봤습니다. 보기 좋은지와 내용이 맞는지는 브라우저에서 확인하세요.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
