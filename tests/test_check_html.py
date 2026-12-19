"""업무용 템플릿의 HTML 검사 스크립트."""
import importlib.util
import subprocess
import sys
import unittest

from tests.helpers import KIT, TempDirTestCase

SCRIPT = KIT / "template-work/tools/check_html.py"


def load():
    spec = importlib.util.spec_from_file_location("kit_check_html", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def page(body, head=""):
    return ('<!doctype html>\n<html lang="ko">\n<head><meta charset="utf-8"><title>t</title>'
            f"{head}</head>\n<body>{body}</body>\n</html>\n")


def errors(html):
    return load().check(html.encode("utf-8"))[0]


def notes(html):
    return load().check(html.encode("utf-8"))[1]


class CheckHtmlTests(unittest.TestCase):
    def test_clean_page_passes(self):
        self.assertEqual(errors(page("<h1>제목</h1><p>본문")), [])

    def test_missing_charset_or_title_fails(self):
        self.assertTrue(any("charset" in e for e in errors("<html><head><title>t</title></head><body></body></html>")))
        self.assertTrue(any("title" in e for e in errors(page("").replace("<title>t</title>", "<title> </title>"))))
        self.assertTrue(any("title" in e for e in errors(page("").replace("<title>t</title>", ""))))
        self.assertEqual(errors(page("").replace('charset="utf-8"', "CHARSET=UTF-8")), [])

    def test_external_loads_fail(self):
        for bad in ('<script src="https://cdn.example/a.js"></script>',
                    '<img src="http://example.com/a.png">',
                    '<iframe src="//example.com/x"></iframe>',
                    '<video><source src="https://example.com/a.mp4"></video>',
                    '<object data="https://example.com/a.swf"></object>',
                    '<div style="background:url(https://example.com/a.png)"></div>',
                    "<SCRIPT SRC=HTTPS://cdn.example/a.js></SCRIPT>",
                    "<img src='https://example.com/a.png'>"):
            self.assertTrue(any("외부 주소" in e for e in errors(page(bad))), bad)
        for bad in ('<link rel="stylesheet" href="https://fonts.example/css">',
                    '<style>@import url("https://example.com/a.css");</style>',
                    '<style>@import "https://example.com/a.css";</style>',
                    "<style>body{background:url(//example.com/a.png)}</style>"):
            self.assertTrue(any("외부 주소" in e for e in errors(page("", head=bad))), bad)

    def test_failures_name_the_line(self):
        (error,) = errors(page('\n\n<img src="http://example.com/a.png">'))
        self.assertIn("6번째 줄", error)   # doctype, html, head, body, 빈 줄 다음

    def test_links_data_urls_and_local_files_are_not_loads(self):
        ok = ('<a href="https://example.com">링크</a><img src="data:image/png;base64,AAAA">'
              '<img src="logo.png"><svg viewBox="0 0 10 10"><rect width="5" height="5"/></svg>'
              '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>')
        self.assertEqual(errors(page(ok)), [])
        self.assertTrue(any("링크 1" in n for n in notes(page(ok))))

    def test_unclosed_and_mismatched_tags_fail(self):
        for bad in ("<div><span>a</div>", "<div>a", "<table><tr><td>a</table></div>", "<section><h2>a</section>"):
            self.assertTrue(any("태그" in e for e in errors(page(bad))), bad)

    def test_optional_and_void_tags_are_not_errors(self):
        ok = ("<p>a<p>b<ul><li>a<li>b</ul><table><tr><td>a<td>b<tr><td>c</table><br><hr><img src='a.png'><input>"
              "<dl><dt>a<dd>b</dl><select><option>a<option>b</select><div><p>a</div>")
        self.assertEqual(errors(page(ok)), [])

    def test_script_and_style_text_is_not_read_as_tags(self):
        ok = '<script>var s = "<div>"; if (1 < 2) { s = "</span>"; }</script><style>a > b { color: red }</style>'
        self.assertEqual(errors(page(ok)), [])

    def test_leftovers_are_notes_not_failures(self):
        html = page("<p>매출 [확인 필요]</p>\n<p>Lorem ipsum</p><p>TODO</p><p>00건</p>"
                    '<script>fetch("https://api.example/x")</script>').replace(' lang="ko"', "")
        self.assertEqual(errors(html), [])
        text = "\n".join(notes(html))
        for s in ("[확인 필요] 1", "채우지 않은", "lang", "스크립트"):
            self.assertIn(s, text)
        self.assertEqual(notes(page("<p>본문</p>")), [])

    def test_encoding(self):
        self.assertTrue(any("UTF-8" in e for e in load().check(page("한글").encode("cp949"))[0]))
        self.assertEqual(load().check(b"\xef\xbb\xbf" + page("한글").replace("\n", "\r\n").encode("utf-8"))[0], [])

    def test_script_has_no_template_placeholders(self):
        self.assertNotIn("{{", SCRIPT.read_text(encoding="utf-8"))   # 설치할 때 {{PYTHON}}만 바뀌어야 한다

    def test_self_closing_html_element_is_not_closed(self):
        # 브라우저는 <div/>의 /를 무시한다. 닫힌 것으로 치면 뒤의 내용을 삼키는 페이지가 통과한다.
        for bad in ('<div class="spacer"/><p>a</p>', '<i class="icon"/> 글자',
                    '<script src="app.js"/><p>x</p>', "<textarea/>"):
            self.assertTrue(any("닫히지 않았습니다" in e and "/>" in e for e in errors(page(bad))), bad)
        for good in ('<br/><hr/><img src="a.png"/>', "<svg/>", "<math><mi/></math>",
                     '<svg viewBox="0 0 1 1"><rect width="1" height="1"/><g><path d="M0 0"/></g></svg>'):
            self.assertEqual(errors(page(good)), [], good)

    def test_svg_pictures_from_outside_fail(self):
        for bad in ('<svg><image href="https://example.com/a.png"/></svg>',
                    '<svg><image xlink:href="//example.com/a.png"/></svg>',
                    '<svg><use href="https://example.com/s.svg#i"/></svg>',
                    '<svg><filter><feImage href="https://example.com/a.png"/></filter></svg>'):
            self.assertTrue(any("외부 주소" in e for e in errors(page(bad))), bad)
        self.assertEqual(errors(page('<svg><defs><g id="i"/></defs><use href="#i"/></svg>')), [])

    def test_markdown_fence_around_the_page_fails(self):
        wrapped = "```html\n" + page("<p>a</p>") + "```\n"
        self.assertTrue(any("```" in e and "다음 행동" in e for e in errors(wrapped)))


class CheckHtmlCommandTests(TempDirTestCase):
    def run_script(self, *files):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, files)], stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", timeout=60)

    def test_command_exit_codes_and_messages(self):
        good = self.root / "good.html"
        good.write_text(page("<h1>a</h1>"), encoding="utf-8")
        bad = self.root / "bad.html"
        bad.write_text(page("<div>"), encoding="utf-8")
        r = self.run_script(good)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("통과  ", r.stdout)
        r = self.run_script(good, bad)
        self.assertEqual(r.returncode, 1)
        for s in ("통과  ", "실패  ", "다음 행동"):
            self.assertIn(s, r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_wrong_usage_is_code_two(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 2)
        self.assertIn("사용법", r.stdout)
        r = self.run_script(self.root / "none.html")
        self.assertEqual(r.returncode, 2)
        self.assertIn("none.html", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
