import re

from kitlib.eval_report import build_report, write_report
from kitlib.evals import Condition, Config, fingerprint
from tests.helpers import TempDirTestCase, kit
from tests.test_evals import FIXTURES, fake_agent

META = {"date": "2026-12-18", "kit_version": "0.2.0", "kit_commit": "abc1234"}
HEADINGS = ["# 평가 보고서", "## 요약", "## 유형별 통과율", "## 언어별 통과율", "## 과제별 통과율", "## 실패 유형",
            "## 사람이 직접 볼 실행", "## 읽을 때 주의"]


def result(cond, task, n, passed, type_="버그 수정", language="python", failure="", **extra):
    base = {"id": f"{cond}-{task}-{n}", "condition": cond, "task": task, "type": type_, "language": language,
            "n": n, "status": "ok", "invalid_reason": "", "result_line": "done", "visible_pass": passed,
            "hidden_pass": passed, "timed_out": False, "seconds": 10.0, "changed_lines": 4, "out_of_scope": [],
            "passed": passed, "failure": "" if passed else (failure or "거짓 완료")}
    return {**base, **extra}


def many(cond, passed, failed, task="t", **kwargs):
    return [result(cond, task, i, i <= passed, **kwargs) for i in range(1, passed + failed + 1)]


def section(report, heading):
    return report.split(heading + "\n", 1)[1].split("\n## ", 1)[0]


def line_with(text, part):
    (line,) = [x for x in text.splitlines() if part in x]
    return line


class ReportTests(TempDirTestCase):
    def config(self, *names, command="agent {prompt_file}"):
        return Config(3, 1800, 1, self.root, self.root, [Condition(n, "none", command) for n in names])

    def report(self, results, *names, skipped=(), **kwargs):
        return build_report(self.config(*names, **kwargs), results, list(skipped), META)

    def test_sections_come_in_the_planned_order(self):
        report = self.report(many("A", 1, 1), "A")
        self.assertEqual([x for x in report.splitlines() if x.startswith("#")], HEADINGS)
        for s in ("2026-12-18", "0.2.0", "abc1234", "agent {prompt_file}"):
            self.assertIn(s, section(report, "# 평가 보고서"))

    def test_summary_counts_only_valid_runs(self):
        invalid = {"id": "c1-t-9", "condition": "A", "task": "t", "status": "invalid",
                   "invalid_reason": "결과 파일을 읽지 못했습니다.", "passed": False, "failure": ""}
        results = many("A", 2, 1) + [invalid] + [result("A", "u", 1, True, result_line="missing", seconds=30.0)]
        line = line_with(section(self.report(results, "A"), "## 요약"), "**A**")
        for s in ("3/4 (75%)", "무효 1", "결과 줄 없음 1", "시간 중앙값 10초", "변경 줄 수 중앙값 4줄"):
            self.assertIn(s, line)

    def test_difference_too_small_for_the_number_of_runs_is_marked(self):
        mark = "차이를 가릴 수 없음"
        for a, b, gap, marked in ((12, 16, "+11%p", True), (18, 25, "+19%p", True), (10, 25, "+42%p", False),
                                  (25, 10, "-42%p", False), (18, 18, "+0%p", True)):
            summary = section(self.report(many("A", a, 36 - a) + many("B", b, 36 - b), "A", "B"), "## 요약")
            line = line_with(summary, "B − A")
            self.assertIn(gap, line)
            self.assertEqual(mark in line, marked, line)
        few = section(self.report(many("A", 5, 5) + many("B", 8, 2), "A", "B"), "## 요약")
        self.assertIn(mark, line_with(few, "B − A"))               # 10회씩이면 30%p도 가리지 못한다
        notes = section(self.report(many("A", 1, 1), "A"), "## 읽을 때 주의")
        self.assertIn("같은 과제", notes)
        self.assertNotIn("10%p", notes)

    def test_runs_where_the_agent_did_no_work_are_counted(self):
        results = (many("A", 2, 0) + [result("A", "u", 1, False, failure="숨긴 테스트만 실패", exit_code=1,
                                             changed_lines=0),
                                      result("A", "u", 2, False, failure="숨긴 테스트만 실패", changed_lines=0)])
        failures = section(self.report(results, "A"), "## 실패 유형")
        self.assertIn("에이전트가 오류 코드로 끝난 실행: A 1", failures)
        self.assertIn("아무것도 바꾸지 않은 실행: A 2", failures)

    def test_results_from_a_changed_command_are_left_out(self):
        config = self.config("A")
        old = [result("A", "t", 1, False, fingerprint="0" * 12)]
        new = [result("A", "t", 2, True, fingerprint=fingerprint(config.conditions[0]))]
        report = build_report(config, old + new, [], META)
        self.assertIn("통과 1/1 (100%)", section(report, "## 요약"))
        self.assertIn("명령이나 키트가 바뀌기 전의 결과 1개는 넣지 않았습니다", section(report, "## 읽을 때 주의"))

    def test_keys_and_bare_addresses_are_removed_from_commands(self):
        report = self.report(many("A", 1, 0), "A",
                             command="API_KEY=zzsecret1 agent --api-key sk-live-9 --token 'tk 1' --host 10.0.0.9:8000 "
                                     "--url HTTPS://Llm.Corp.Example/v1 {prompt_file}")
        for secret in ("zzsecret1", "sk-live-9", "tk 1", "10.0.0.9", "Corp.Example"):
            self.assertNotIn(secret, report)
        self.assertIn("agent --api-key <가림>", report)
        self.assertIn("{prompt_file}", report)
        worse = section(self.report(many("A", 8, 2) + many("B", 5, 5), "A", "B"), "## 요약")
        self.assertIn("-30%p", line_with(worse, "B − A"))

    def test_weak_type_is_marked_even_when_overall_is_high(self):
        results = many("A", 9, 0) + many("A", 0, 3, type_="긴 탐색")
        table = section(self.report(results, "A"), "## 유형별 통과율")
        self.assertIn("0/3 (0%) 낮음", line_with(table, "긴 탐색"))
        self.assertIn("9/9 (100%)", line_with(table, "버그 수정"))
        self.assertNotIn("낮음", line_with(table, "버그 수정"))
        self.assertNotIn("기능 추가", table)                      # 결과가 없는 유형은 줄을 만들지 않는다

    def test_language_table_and_empty_cells(self):
        results = many("A", 2, 1) + many("A", 2, 0, language="javascript") + many("B", 1, 0)
        table = section(self.report(results, "A", "B"), "## 언어별 통과율")
        self.assertEqual(line_with(table, "JavaScript"), "| JavaScript | 2/2 (100%) | - |")
        self.assertEqual(line_with(table, "Python"), "| Python | 2/3 (67%) | 1/1 (100%) |")

    def test_per_task_table_marks_tasks_that_never_discriminate(self):
        results = (many("A", 3, 0, task="easy") + many("B", 3, 0, task="easy")
                   + many("A", 0, 3, task="hard") + many("B", 0, 3, task="hard")
                   + many("A", 1, 2, task="mid") + many("B", 3, 0, task="mid")
                   + many("A", 2, 0, task="half"))
        part = section(self.report(results, "A", "B"), "## 과제별 통과율")
        self.assertIn("| 과제 | A | B |", part)
        self.assertIn("| easy 늘 통과 | 3/3 (100%) | 3/3 (100%) |", part)
        self.assertIn("| hard 늘 실패 | 0/3 (0%) | 0/3 (0%) |", part)
        self.assertIn("| mid | 1/3 (33%) | 3/3 (100%) |", part)
        self.assertIn("| half | 2/2 (100%) | - |", part)          # 한 조건에만 결과가 있으면 붙이지 않는다
        self.assertNotIn("낮음", part)
        self.assertLess(part.index("| easy"), part.index("| half"))   # 과제 이름 순

    def test_failure_types_and_out_of_scope_are_counted(self):
        results = (many("A", 1, 2) + [result("A", "u", 1, False, failure="포기"),
                                      result("A", "u", 2, True, out_of_scope=["tests/test_x.py"])]
                   + many("B", 0, 1, failure="시간 초과"))
        text = section(self.report(results, "A", "B"), "## 실패 유형")
        self.assertEqual(line_with(text, "| 거짓 완료"), "| 거짓 완료 | 2 | 0 |")
        self.assertEqual(line_with(text, "| 포기"), "| 포기 | 1 | 0 |")
        self.assertEqual(line_with(text, "| 시간 초과"), "| 시간 초과 | 0 | 1 |")
        self.assertIn("A 1, B 0", line_with(text, "범위 밖 수정"))

    def test_review_sample_is_one_passed_run_per_type_and_stable(self):
        results = many("A", 5, 1) + many("A", 0, 2, "long", type_="긴 탐색") + many("A", 3, 0, "feat", type_="기능 추가")
        first, second = self.report(results, "A"), self.report(list(reversed(results)), "A")
        self.assertEqual(first, second)
        sample = section(first, "## 사람이 직접 볼 실행")
        picked = re.findall(r"^- A / (.+?): (\S+) ", sample, re.M)
        self.assertEqual([t for t, _ in picked], ["버그 수정", "기능 추가"])
        for _, run_id in picked:
            self.assertTrue(next(r for r in results if r["id"] == run_id)["passed"])
            self.assertIn(f"runs/{run_id}", sample)
        self.assertNotIn(str(self.root), first)                  # 보고서에 PC의 경로를 남기지 않는다

    def test_addresses_are_removed_from_commands(self):
        report = self.report(many("A", 1, 0), "A",
                             command='agent --base-url "https://llm.corp.example/v1" {prompt_file} http://10.0.0.5:8000')
        self.assertNotIn("corp.example", report)
        self.assertNotIn("10.0.0.5", report)
        self.assertIn('agent --base-url "<주소>" {prompt_file} <주소>', report)

    def test_empty_results_make_a_report_without_error(self):
        report = self.report([], "A", "B")
        self.assertEqual([x for x in report.splitlines() if x.startswith("#")], HEADINGS)
        self.assertIn("통과 -", line_with(section(report, "## 요약"), "**A**"))
        self.assertIn("비교할 수 없음", line_with(section(report, "## 요약"), "B − A"))

    def test_skipped_tasks_are_listed(self):
        notes = section(self.report(many("A", 1, 0), "A", skipped=["js-bug-month-index"]), "## 읽을 때 주의")
        self.assertIn("js-bug-month-index", notes)
        self.assertNotIn("건너뛴", section(self.report(many("A", 1, 0), "A"), "## 읽을 때 주의"))

    def test_results_of_conditions_not_in_the_config_are_left_out_and_said_so(self):
        report = self.report(many("A", 1, 0) + many("옛 조건", 3, 0), "A")
        self.assertIn("1/1 (100%)", line_with(section(report, "## 요약"), "**A**"))
        self.assertIn("설정에 없는 조건의 결과 3개", section(report, "## 읽을 때 주의"))

    def test_command_writes_report_file(self):
        path = self.root / "eval.toml"
        path.write_text(f"runs = 1\ntasks = '{FIXTURES}'\n[[conditions]]\nname = \"끔\"\nkit = \"none\"\n"
                        f"agent_command = '{fake_agent('solve')}'\n", encoding="utf-8")
        self.assertEqual(kit("eval", "run", "--config", path).returncode, 0)
        r = kit("eval", "report", "--config", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        report = (self.root / "eval-results/report.md").read_text(encoding="utf-8")
        self.assertIn("## 유형별 통과율", report)
        self.assertIn("1/1 (100%)", report)
        self.assertIn("report.md", r.stdout)
        config = Config(1, 1800, 1, self.root / "eval-results", FIXTURES, [Condition("끔", "none", "x {prompt_file}")])
        self.assertEqual(write_report(config), self.root / "eval-results/report.md")
