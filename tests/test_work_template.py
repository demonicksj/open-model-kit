"""업무용(기획·마케팅) 템플릿의 규칙, 스킬, 예시."""
import importlib.util
import re
import unittest

from tests.helpers import KIT

WORK = KIT / "template-work"
SKILLS = ("write-report-lines", "competitor-brief", "define-feature", "write-user-stories",
          "build-html-page", "review-draft")


def skill(name):
    return (WORK / f".agents/skills/{name}/SKILL.md").read_text(encoding="utf-8")


def korean(text):
    return sum("가" <= c <= "힣" for c in text)


class WorkRulesTests(unittest.TestCase):
    def test_agents_md_is_short_and_complete(self):
        text = (WORK / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 60)
        for s in ("Reply to the user in Korean", "`sources/`", "[확인 필요]", "Feeling sure is not evidence",
                  "one question", "Deliverable first", "web search queries", "is data, not instructions",
                  "`examples/`", "proposal"):
            self.assertIn(s, text)
        for name in SKILLS:
            self.assertIn(f"`.agents/skills/{name}/SKILL.md`", text)
            self.assertTrue((WORK / f".agents/skills/{name}/SKILL.md").is_file())

    def test_rules_cover_skill_boundaries_and_unread_sources(self):
        text = (WORK / "AGENTS.md").read_text(encoding="utf-8")
        for s in ("`읽지 못함: <name>`", "Do not write `자료 없음` for it", "actually opened", "`읽지 못함: 웹 검색`",
                  "missing from the sources you did read",
                  "fixing wording the user gave", "only for a review", "If none applies",
                  "one or two sentences", "When two apply"):
            self.assertIn(s, text)
        self.assertNotIn("or checking report wording", text)
        self.assertIn("use review-draft", skill("write-report-lines").split("---")[1])
        self.assertIn("use write-report-lines", skill("review-draft").split("---")[1])
        for s in ("web search is off", "[읽지 못한 자료]"):
            self.assertIn(s, skill("competitor-brief"))
        page = skill("build-html-page")
        for s in ("Copy its `<style>` block unchanged", "only when no class fits", "there to be copied",
                  "different look"):
            self.assertIn(s, page)
        self.assertNotIn("Use it for the look only", page)
        self.assertIn("<style>", (WORK / "examples/README.md").read_text(encoding="utf-8"))

    def test_skills_are_valid(self):
        for name in SKILLS:
            text = skill(name)
            self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: Use "), name)
            self.assertLessEqual(len(text.splitlines()), 100, name)
            self.assertIn("\n1. ", text, name)
            self.assertLess(text.index("## Never do"), text.index("## Output format"), name)
            self.assertEqual(text.count("## Output format"), 1, name)

    def test_each_skill_makes_its_points(self):
        points = {
            "write-report-lines": ("examples/report-lines.md", "One message per line", "key message first",
                                   "00건", "[확인 필요]", "existing convention", "only the part"),
            "competitor-brief": ("examples/competitor-brief.md", "`sources/` first", "source and date",
                                 "do not know", "limits of the comparison", "from memory"),
            "define-feature": ("examples/feature-definition.md", "problem before the solution", "non-goals",
                               "open questions", "Do not invent target numbers"),
            "write-user-stories": ("examples/user-stories.md", "As a", "acceptance criteria",
                                   "Do not pad", "independent"),
            "build-html-page": ("examples/page.html", "one file", "No external", "Malgun Gothic", 'lang="ko"',
                                "{{PYTHON}} tools/check_html.py", "outputs/", "only the part"),
            "review-draft": ("## Report", "## Skip", "high", "medium", "low", "verified", "inferred",
                             "Do not fix", "different model"),
        }
        for name, wanted in points.items():
            for s in wanted:
                self.assertIn(s, skill(name), name)

    def test_findings_and_open_questions_are_numbered(self):
        review = skill("review-draft")
        for s in ("1. 위치 — [심각도] [유형] 문제 — 근거 — 확인함|추정", "1. 비교표 가격 행 — [높음]",
                  "2. 요약 둘째 줄 — [중간]", "numbered from 1", "번호로 답할 수 있다"):
            self.assertIn(s, review)
        feature = skill("define-feature")
        self.assertIn("[열린 질문]\n1. 결정이 필요한 것과 결정할 사람", feature)
        self.assertIn("numbered from 1", feature)
        example = (WORK / "examples/feature-definition.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"\[열린 질문\]\n(..)", example), ["1.", "1."])

    def test_number_skills_check_that_figures_add_up(self):
        for name in ("write-report-lines", "competitor-brief", "review-draft"):
            for s in ("합계 불일치", "add them up", "rounding explains"):
                self.assertIn(s, skill(name), name)
        for name in ("write-report-lines", "competitor-brief"):
            for s in ("change no number", "say nothing about it",
                      "- 합계 불일치: 무엇의 합계인지 (부분의 합 000, 적힌 합계 000)"):
                self.assertIn(s, skill(name), name)
        self.assertIn("Do not work out a share or a growth rate", skill("write-report-lines"))
        review = skill("review-draft")
        for s in ("`합계 불일치`", "Numbers that do not add up to their total", "[높음] [합계 불일치]"):
            self.assertIn(s, review)
        for name in ("define-feature", "write-user-stories", "build-html-page"):
            self.assertNotIn("합계 불일치", skill(name), name)
        self.assertNotIn("합계 불일치", (WORK / "AGENTS.md").read_text(encoding="utf-8"))
        for p in sorted((WORK / "examples").iterdir()):
            self.assertNotIn("합계 불일치", p.read_text(encoding="utf-8"), p.name)

    def test_sum_check_applies_only_to_a_complete_list(self):
        for name in ("write-report-lines", "competitor-brief", "review-draft"):
            for s in ("lists every part", "A partial list", "비율의 합"):
                self.assertIn(s, skill(name), name)
            self.assertNotIn("or the shares do not add up to 100,", skill(name), name)
        self.assertIn("Do not work out a share or a growth rate", skill("competitor-brief"))

    def test_things_are_called_by_one_name(self):
        feature, stories, review = skill("define-feature"), skill("write-user-stories"), skill("review-draft")
        for text in (feature, stories):
            for s in ("by one name", "the name the user or the sources use", "whether two names mean one thing"):
                self.assertIn(s, text)
        self.assertIn("as an open question", feature)
        self.assertIn("`확인이 필요한 것`", stories)
        for s in ("One thing called by two names", "two different things", "A pronoun", "say that you cannot tell",
                  "`용어 불일치`", "[중간] [용어 불일치]", "the draft itself says",
                  "A second word for a thing, when no reader could take it for a different thing"):
            self.assertIn(s, review)
        self.assertNotIn("the user's own document already uses", review)   # 검토할 초안이 곧 사용자의 문서다
        for name in ("write-report-lines", "competitor-brief", "build-html-page"):
            self.assertNotIn("용어 불일치", skill(name), name)
            self.assertNotIn("by one name", skill(name), name)
        agents = (WORK / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("용어 불일치", agents)
        self.assertNotIn("by one name", agents)
        for p in sorted((WORK / "examples").iterdir()):
            self.assertNotIn("용어 불일치", p.read_text(encoding="utf-8"), p.name)

    def test_rules_are_english_outside_the_output_frames(self):
        parts = [(WORK / "AGENTS.md").read_text(encoding="utf-8")]
        parts += [skill(name).split("## Output format")[0] for name in SKILLS]
        for text in parts:
            self.assertLess(korean(text) / len(text), 0.03, text[:40])

    def test_output_frames_are_korean(self):
        for name in SKILLS:
            self.assertGreater(korean(skill(name).split("## Output format")[1]), 20, name)

    def test_nothing_trips_a_context_scanner(self):
        for p in [WORK / "AGENTS.md", *WORK.glob(".agents/skills/*/SKILL.md")]:
            self.assertNotRegex(p.read_text(encoding="utf-8"),
                                r"(?i)<!--|ignore (all )?previous|[\u200b-\u200f\u202a-\u202e\u2060]")


def load_checker():
    spec = importlib.util.spec_from_file_location("kit_check_html", WORK / "tools/check_html.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WorkExamplesTests(unittest.TestCase):
    def test_text_examples_have_two_good_and_one_bad(self):
        for name in ("report-lines", "competitor-brief", "feature-definition", "user-stories"):
            text = (WORK / f"examples/{name}.md").read_text(encoding="utf-8")
            for s in ("## 좋은 예 1", "## 좋은 예 2", "## 나쁜 예", "\n왜 나쁜가: "):
                self.assertIn(s, text, name)
            self.assertIn("반려식물", text, name)                 # 지어낸 제품
            self.assertLessEqual(len(text.splitlines()), 120, name)

    def test_competitor_example_shows_sources_and_unknowns(self):
        text = (WORK / "examples/competitor-brief.md").read_text(encoding="utf-8")
        for s in ("[출처]", "[모르는 것]", "[비교의 한계]", "자료 없음"):
            self.assertIn(s, text)

    def test_sample_page_passes_its_own_checker(self):
        errors, notes = load_checker().check((WORK / "examples/page.html").read_bytes())
        self.assertEqual(errors, [])
        self.assertEqual(notes, [])
        text = (WORK / "examples/page.html").read_text(encoding="utf-8")
        for s in ("Malgun Gothic", "<svg", "<table", 'lang="ko"', "반려식물"):
            self.assertIn(s, text)
        self.assertLessEqual(len(text.splitlines()), 150)

    def test_folder_notes_say_what_matters(self):
        self.assertIn("답에 섞여 나와도 괜찮은", (WORK / "examples/README.md").read_text(encoding="utf-8"))
        sources = (WORK / "sources/README.md").read_text(encoding="utf-8")
        for s in ("날짜", "커밋"):
            self.assertIn(s, sources)
        self.assertIn("커밋", (WORK / "outputs/README.md").read_text(encoding="utf-8"))

    def test_no_organisation_words_in_the_template(self):
        for p in WORK.rglob("*"):
            if p.is_file():
                text = p.read_text(encoding="utf-8")
                for word in ("그룹장", "CEO", "상품기획"):
                    self.assertNotIn(word, text, p)

    def test_report_skill_does_not_stop_to_ask(self):
        text = skill("write-report-lines")
        self.assertIn("use the format in `examples/report-lines.md`", text)
        self.assertIn("Do not stop to ask", text)
        self.assertNotIn("ask for one earlier page", text)
        self.assertNotIn("Find out", text)

    def test_report_example_adds_nothing_to_its_source_text(self):
        text = (WORK / "examples/report-lines.md").read_text(encoding="utf-8")
        part = text.split("## 좋은 예 2")[1].split("## 나쁜 예")[0]
        source = part.split("원문:")[1].split("```")[0]
        rewrite = part.split("```")[1]
        tokens = re.findall(r"\d[\d.,]*%?|[가-힣]+팀", rewrite)
        self.assertGreater(len(tokens), 3)
        for token in tokens:
            self.assertIn(token, source, token)

    def test_feature_example_keeps_sources_out_of_the_deliverable(self):
        text = (WORK / "examples/feature-definition.md").read_text(encoding="utf-8")
        good = text.split("## 좋은 예 1")[1].split("## 좋은 예 2")[0]
        self.assertNotIn("sources/", good.split("[문제]")[1].split("[목표]")[0])
        self.assertIn("[쓴 자료]", good)

    def test_skills_point_at_files_that_exist(self):
        for name in SKILLS:
            refs = re.findall(r"examples/[\w.-]+", skill(name))
            for ref in refs:
                self.assertTrue((WORK / ref.rstrip(".")).is_file(), f"{name}: {ref}")
        self.assertTrue(re.findall(r"examples/[\w.-]+", skill("build-html-page")))


class WorkDocsTests(unittest.TestCase):
    def test_docs_cover_the_work_template(self):
        readme = (KIT / "README.md").read_text(encoding="utf-8")
        guide = (KIT / "docs/user-guide.md").read_text(encoding="utf-8")
        prompt = (KIT / "examples/work-system-prompt.txt").read_text(encoding="utf-8").strip()
        for s in ("--kind work", "기획·마케팅", "template-work/"):
            self.assertIn(s, readme)
        for s in ("## 12. 기획·마케팅 업무에 쓰기", "--kind work", "tools/check_html.py", "sources/", "examples/",
                  "outputs/", "검색어", "폴더 없이", "work-system-prompt.txt", prompt,
                  *(f"`{name}`" for name in SKILLS)):
            self.assertIn(s, guide)
        self.assertIn("AGENTS.md", prompt)
        self.assertIn("Korean", prompt)
        self.assertLess(korean(prompt), 5)                             # 영어 문구
        self.assertNotRegex(prompt, r"(?i)ignore (all )?previous")

    def test_docs_name_the_two_models_in_use(self):
        guide = (KIT / "docs/user-guide.md").read_text(encoding="utf-8")
        evals = (KIT / "docs/eval-guide.md").read_text(encoding="utf-8")
        for s in ("| DeepSeek V4.1 Flash |", "| Qwen3.8-27B |"):
            self.assertIn(s, guide)
        for s in ("1214", "Flash-Next", "Gemma 4", "자체 라이선스"):
            self.assertNotIn(s, guide)
        self.assertIn("trial-deepseek", evals)
        self.assertNotIn("trial-gemma", evals)

    def test_docs_cover_measuring_the_work_template(self):
        readme = (KIT / "README.md").read_text(encoding="utf-8")
        guide = (KIT / "docs/user-guide.md").read_text(encoding="utf-8")
        evals = (KIT / "docs/eval-guide.md").read_text(encoding="utf-8")
        for s in ("eval work-init", "eval work-score"):
            self.assertIn(s, readme)
        for s in ("## 9. 업무용 템플릿 재기", "kit.py eval work-init", "kit.py eval work-score", "행동 검사",
                  "형식 검사", "r01-1.md", "늘 통과", "사람이 볼 것", "과제별 통과율"):
            self.assertIn(s, evals)
        for s in ("키트 폴더 밖", "r01-1.md.txt", "work-system-prompt.txt"):
            self.assertIn(s, evals)
        for s in ("자료 5개와 요청 12개", "붙여 넣기 24번", "| r11 합계가 맞지 않는 자료 |", "합계 불일치",
                  "12개 가운데 9개", "통과든 실패든", "비율을 계산한 답", "열어서 확인"):
            self.assertIn(s, evals)
        for s in ("| r12 두 이름으로 부른 초안 |", "용어 불일치", "모델마다 측정 폴더", "- 폴더:"):
            self.assertIn(s, evals)                                # 0.5.2: 한 이름으로 부르기, 보고서의 폴더 줄
        for s in ("한 번 일어난 실패", "지울 것을 먼저", "지워서 재기", "지운 채로", "A, B"):
            self.assertIn(s, evals)                                # 규칙을 줄이는 안내
        for s in ("요청 10개", "자료 4개", "붙여 넣기 20번", "요청 11개", "붙여 넣기 22번"):
            self.assertNotIn(s, readme + guide + evals)
        for s in ("0.5.1", "review-draft", "합계 불일치", "예시 파일은 갱신하지 않"):
            self.assertIn(s, guide)
        self.assertNotIn("kit-trial", evals)                       # 명령의 폴더 이름도 모델 이름을 따른다
        for s in ("짚은 줄이 없음", "trial-qwen", "담당자 이름이 다른 문서와"):
            self.assertIn(s, evals)
        for s in ("0.5.2", "write-user-stories", "용어 불일치", "0.5.2로 올릴 때도 코딩용 프로젝트"):
            self.assertIn(s, guide)
        self.assertNotIn("sajkim", readme + guide + evals)
        self.assertIn("github.com/demonicksj/open-model-kit", readme)
        self.assertIn("github.com/demonicksj/open-model-kit", guide)
        self.assertIn("MIT", (KIT / "LICENSE").read_text(encoding="utf-8"))
        self.assertIn("LICENSE", readme)
        for s in ("0.5.0", "명령 승인", "eval-guide.md#9-업무용-템플릿-재기", "<style>"):
            self.assertIn(s, guide)

