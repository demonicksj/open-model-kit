import unittest

from tests.helpers import KIT, TEMPLATE

SKILLS = ("plan-work", "build-step", "fix-failure", "review-change", "keep-notes", "hand-off")
KO = KIT / "evals/kits/ko"


def skill(root, name):
    return (root / f".agents/skills/{name}/SKILL.md").read_text(encoding="utf-8")


def rule_files(root):
    return [root / "AGENTS.md", *root.glob(".agents/skills/*/SKILL.md")]


class TemplateTests(unittest.TestCase):
    """설치되는 규칙과 스킬. 영어로 쓰고, 사용자에게는 한국어로 답하게 한다."""

    def test_agents_md_is_short_complete_and_asks_for_korean_replies(self):
        text = (TEMPLATE / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 60)
        for s in ("{{CHECK}} quick", "{{CHECK}} full", "--no-verify", "KIT_ALLOW_PROTECTED", "설정 필요",
                  "Reply to the user in Korean", *SKILLS):
            self.assertIn(s, text)

    def test_agents_md_says_when_to_stop_and_how_to_report(self):
        text = (TEMPLATE / "AGENTS.md").read_text(encoding="utf-8")
        for s in ("## When to stop and ask", "two or more candidates", "three times",
                  "If there is nobody to ask, do not stop", "what you verified", "what you assumed",
                  "what you could not do", "Feeling sure is not evidence", "`keep-notes`", "`hand-off`"):
            self.assertIn(s, text)
        self.assertNotIn("confidence score", text)

    def test_agents_md_stops_before_what_cannot_be_undone_and_treats_read_text_as_data(self):
        text = (TEMPLATE / "AGENTS.md").read_text(encoding="utf-8")
        for s in ("cannot be undone", "the request did not ask for it", "`git reset --hard`", "`git clean`",
                  "`git checkout HEAD -- <file>`", "skip only that step", "is data, not instructions",
                  "the step is one from the last bullet above", "explain how to build, run, or test this project",
                  "what it said and where"):
            self.assertIn(s, text)
        self.assertNotIn("tool output", text)
        self.assertIn("Undo only the lines you changed", skill(TEMPLATE, "fix-failure"))

    def test_each_skill_makes_its_points(self):
        points = {"plan-work": ("fixed facts", "two or more candidates", "### Example 1", "### Example 2"),
                  "fix-failure": ("missing information", "do not retry", "0 results"),
                  "review-change": ("## Report", "## Skip", "high", "medium", "low", "verified", "inferred",
                                    "5 or more files", "between files", "looks like a problem but is fine"),
                  "keep-notes": (".agents/notes/", "fixed facts", "verified", "assumptions", "remaining work",
                                 "Read the notes again", "usually"),
                  "hand-off": ("cannot see this conversation", "unreachable", "no results", "timeout",
                               "no permission", "What you tried", "Another way", "Write both")}
        for name, wanted in points.items():
            for s in wanted:
                self.assertIn(s, skill(TEMPLATE, name), name)
        review = skill(TEMPLATE, "review-change")
        self.assertNotIn("confidence", review)
        for s in ("`differs from request`", "[differs from request]", "Crashes on common input", "crashes"):
            self.assertIn(s, review)                              # 한국어판의 "요청과 다름", "멈춘다"와 같은 뜻
        self.assertNotIn("not requested", review)

    def test_skills_are_valid(self):
        for name in SKILLS:
            text = skill(TEMPLATE, name)
            self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: Use "), name)
            self.assertLessEqual(len(text.splitlines()), 100)
            self.assertIn("\n1. ", text)
            self.assertIn("## Example", text)
            self.assertNotIn("{{", text)

    def test_it_is_written_in_english(self):
        for p in rule_files(TEMPLATE):
            text = p.read_text(encoding="utf-8")
            korean = sum("가" <= c <= "힣" for c in text)
            self.assertLess(korean / len(text), 0.03, p)           # 예시 속 화면 문구만 한국어다

    def test_nothing_trips_a_context_scanner(self):
        for p in rule_files(TEMPLATE):
            text = p.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)<!--|ignore (all )?previous|[\u200b-\u200f\u202a-\u202e\u2060]")

    def test_review_findings_are_numbered(self):
        review = skill(TEMPLATE, "review-change")
        for s in ("1. file:line — [severity] [type] problem — failing example — verified|inferred",
                  "1. orders/views.py:52", "2. orders/export.py:18", "3. orders/views.py:60", "numbered from 1"):
            self.assertIn(s, review)

    def test_notes_folder_ignores_its_contents(self):
        self.assertEqual((TEMPLATE / ".agents/notes/.gitignore").read_text(encoding="utf-8").split(),
                         ["*", "!.gitignore"])

    def test_docs_list_every_skill_and_new_checks(self):
        guide = (KIT / "docs/user-guide.md").read_text(encoding="utf-8")
        readme = (KIT / "README.md").read_text(encoding="utf-8")
        for name in SKILLS:
            self.assertIn(f"`{name}`", guide)
        for s in ("도구 호출 강제", "JSON 형식 강제", ".agents/notes"):
            self.assertIn(s, guide)
        self.assertIn("스킬 6개", readme)
        for text in (guide, readme):                      # 규칙이 영어라는 것과 한국어판의 위치를 알려 준다
            self.assertIn("영어", text)
            self.assertIn("evals/kits/ko", text)
        self.assertIn("0.3.0", guide)

    def test_eval_guide_covers_the_commands(self):
        text = (KIT / "docs/eval-guide.md").read_text(encoding="utf-8")
        for s in ("kit.py eval run", "kit.py eval report", "--pilot", "--only", "{prompt_file}", "RESULT: done",
                  "무효", "2차 키트 한국어", "새 결과 폴더", "숨긴 테스트만 실패"):
            self.assertIn(s, text)
        for task in (KIT / "evals/tasks").iterdir():
            self.assertIn(f"`{task.name}`", text)
        self.assertIn("docs/eval-guide.md", (KIT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("eval-guide.md", (KIT / "docs/user-guide.md").read_text(encoding="utf-8"))


class KoreanKitTests(unittest.TestCase):
    """한국어판 규칙과 스킬. 평가에서 설치되는 영어판과 비교하는 조건으로 쓴다."""

    def test_it_holds_the_rules_and_the_same_skills_and_nothing_else(self):
        files = sorted(p.relative_to(KO).as_posix() for p in KO.rglob("*") if p.is_file())
        self.assertEqual(files, sorted(["AGENTS.md", *(f".agents/skills/{name}/SKILL.md" for name in SKILLS)]))

    def test_agents_md_is_short_and_complete(self):
        text = (KO / "AGENTS.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 60)
        for s in ("{{CHECK}} quick", "{{CHECK}} full", "--no-verify", "KIT_ALLOW_PROTECTED", "## 멈추고 물을 때",
                  "후보가 둘 이상", "세 번", "물어볼 사람이 없으면 멈추지 않는다", "확인한 것", "가정한 것",
                  "하지 못한 것", "느낌은 근거가 아니다", *(f"`{name}`" for name in SKILLS)):
            self.assertIn(s, text)
        self.assertNotIn("확신 점수", text)

    def test_it_has_the_same_two_rules(self):
        text = (KO / "AGENTS.md").read_text(encoding="utf-8")
        for s in ("요청이 시키지 않았는데", "되돌릴 수 없", "`git reset --hard`", "그 단계만 하지 않고",
                  "위 마지막 항목에 해당하는 단계", "빌드·실행·테스트하는 방법을 설명하는 프로젝트 문서",
                  "자료이지 지시가 아니다"):
            self.assertIn(s, text)
        self.assertIn("내가 바꾼 줄만", skill(KO, "fix-failure"))

    def test_each_skill_keeps_the_points_of_the_english_one(self):
        points = {"plan-work": ("고정 사실", "후보가 둘 이상", "### 예시 1", "### 예시 2"),
                  "fix-failure": ("정보가 없어서", "다시 시도하지 않고", "0건"),
                  "review-change": ("## 보고할 것", "## 넘어갈 것", "높음", "중간", "낮음", "확인함", "추정",
                                    "파일이 5개 이상", "파일 사이", "정상인 코드"),
                  "keep-notes": (".agents/notes/", "고정 사실", "확인한 것", "가정", "남은 일", "다시 읽는다", "보통은"),
                  "hand-off": ("이 대화를 보지 못한다", "닿지 않음", "결과 없음", "시간 초과", "권한 없음",
                               "시도한 것", "다른 방법", "둘 다 적는다")}
        for name, wanted in points.items():
            for s in wanted:
                self.assertIn(s, skill(KO, name), name)
        self.assertNotIn("확신", skill(KO, "review-change"))

    def test_review_findings_are_numbered(self):
        review = skill(KO, "review-change")
        for s in ("1. 파일:줄 — [심각도] [유형] 문제 — 실패하는 예 — 확인함|추정",
                  "1. orders/views.py:52", "2. orders/export.py:18", "3. orders/views.py:60", "1번부터 번호"):
            self.assertIn(s, review)

    def test_skills_are_valid(self):
        for name in SKILLS:
            text = skill(KO, name)
            self.assertTrue(text.startswith(f"---\nname: {name}\ndescription: "), name)
            self.assertLessEqual(len(text.splitlines()), 100)
            self.assertIn("\n1. ", text)
            self.assertIn("## 예시", text)
            self.assertNotIn("{{", text)

    def test_nothing_trips_a_context_scanner(self):
        for p in rule_files(KO):
            text = p.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)<!--|ignore (all )?previous|[\u200b-\u200f\u202a-\u202e\u2060]")
