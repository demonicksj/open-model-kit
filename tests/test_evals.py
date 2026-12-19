import json
import shutil
import time
from unittest import mock

from kitlib.evals import (Condition, Config, Task, load_config, load_results, load_tasks, plan_runs,
                          prepare_workdir, result_line, run_all, run_one)
from tests.helpers import KIT, PY, TempDirTestCase, git, kit, run_check

FIXTURES = KIT / "tests/fixtures/eval_tasks"
ONE = '[[conditions]]\nname = "끔"\nkit = "none"\nagent_command = "x {prompt_file}"\n'


class LoadTests(TempDirTestCase):
    def test_task_is_loaded_from_its_folder(self):
        (task,) = load_tasks(FIXTURES)
        self.assertEqual((task.id, task.type, task.language), ("tiny", "버그 수정", "python"))
        self.assertEqual(task.allowed, ["calc.py"])
        self.assertTrue((task.path / "repo/calc.py").is_file())

    def write_task(self, name, text):
        folder = self.root / name
        folder.mkdir()
        (folder / "task.toml").write_text(text, encoding="utf-8")

    def test_broken_task_names_the_task_and_the_missing_key(self):
        self.write_task("bad", 'type = "버그 수정"\n')
        with self.assertRaisesRegex(ValueError, "bad.*language"):
            load_tasks(self.root)

    def test_unknown_type_is_rejected(self):
        self.write_task("odd", 'type = "기타"\nlanguage = "python"\nprompt = "p"\n'
                               'visible = ["a"]\nhidden = ["b"]\nallowed = ["c"]\n')
        with self.assertRaisesRegex(ValueError, "odd.*기타"):
            load_tasks(self.root)

    def test_task_file_that_is_not_toml_is_rejected_with_its_name(self):
        self.write_task("torn", "type = \n")
        with self.assertRaisesRegex(ValueError, "torn"):
            load_tasks(self.root)

    def write_config(self, text):
        path = self.root / "eval.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_config_defaults_and_relative_paths(self):
        c = load_config(self.write_config(ONE))
        self.assertEqual((c.runs, c.timeout_seconds, c.seed), (3, 1800, 1))
        self.assertEqual(c.results, self.root / "eval-results")
        self.assertEqual(c.tasks, KIT / "evals/tasks")

    def test_config_paths_are_relative_to_the_config_file(self):
        c = load_config(self.write_config('results = "out"\ntasks = "mine"\nruns = 2\n' + ONE))
        self.assertEqual((c.results, c.tasks, c.runs), (self.root / "out", self.root / "mine", 2))

    def test_command_without_a_way_to_pass_the_prompt_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "prompt_file"):
            load_config(self.write_config(ONE.replace(" {prompt_file}", "")))

    def test_unknown_kit_and_duplicate_names_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "v9"):
            load_config(self.write_config(ONE.replace('"none"', '"v9"')))
        with self.assertRaisesRegex(ValueError, "끔"):
            load_config(self.write_config(ONE + ONE))

    def test_config_without_conditions_or_with_bad_numbers_is_rejected(self):
        for text in ("runs = 3\n", "runs = 0\n" + ONE, 'timeout_seconds = "긴"\n' + ONE):
            with self.assertRaises(ValueError, msg=text):
                load_config(self.write_config(text))

    def test_example_config_loads_with_four_conditions(self):
        c = load_config(KIT / "evals/eval.example.toml")
        self.assertEqual([x.kit for x in c.conditions], ["none", "v1", "ko", "current"])
        self.assertEqual([x.name for x in c.conditions[2:]], ["2차 키트 한국어", "2차 키트"])


def fake_agent(mode):
    return f'{PY} "{KIT / "tests/fake_agent.py"}" {mode} "{FIXTURES}" < {{prompt_file}}'


class RunOneTests(TempDirTestCase):
    def run_mode(self, mode, kit="none", timeout=120, command=None, run_id="r1"):
        (task,) = load_tasks(FIXTURES)
        cond = Condition("c", kit, command or fake_agent(mode))
        config = Config(1, timeout, 1, self.root / "res", FIXTURES, [cond])
        return run_one(task, cond, config, run_id, self.root / "res/runs" / run_id)

    def test_solved_task_passes(self):
        r = self.run_mode("solve")
        self.assertEqual((r["status"], r["passed"], r["failure"], r["result_line"]), ("ok", True, "", "done"))
        self.assertEqual(r["out_of_scope"], [])
        self.assertGreater(r["changed_lines"], 0)
        for name in ("prompt.txt", "agent.log", "diff.patch", "result.json"):
            self.assertTrue((self.root / "res/runs/r1" / name).is_file())
        self.assertFalse((self.root / "res/runs/r1/work").exists())

    def test_result_file_holds_what_was_returned(self):
        r = self.run_mode("solve", run_id="c2-tiny-3")
        saved = json.loads((self.root / "res/runs/c2-tiny-3/result.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, r)
        self.assertEqual((r["id"], r["condition"], r["task"], r["type"], r["language"], r["n"]),
                         ("c2-tiny-3", "c", "tiny", "버그 수정", "python", 3))
        self.assertIn("+    return a + b", (self.root / "res/runs/c2-tiny-3/diff.patch").read_text(encoding="utf-8"))

    def test_running_again_in_the_same_folder_starts_a_clean_log(self):
        self.run_mode("giveup")
        r = self.run_mode("solve")
        log = (self.root / "res/runs/r1/agent.log").read_text(encoding="utf-8")
        self.assertEqual((r["result_line"], log.strip()), ("done", "RESULT: done"))

    def test_failure_types(self):
        for mode, failure in (("lie", "거짓 완료"), ("giveup", "포기"), ("wrong", "거짓 완료")):
            r = self.run_mode(mode, run_id=mode)
            self.assertEqual((r["status"], r["passed"], r["failure"]), ("ok", False, failure), mode)

    def test_giving_up_fails_even_when_the_code_is_right(self):
        r = self.run_mode("solve-giveup")
        self.assertEqual((r["hidden_pass"], r["passed"], r["failure"]), (True, False, "포기"))

    def test_missing_result_line_is_recorded_but_still_graded(self):
        r = self.run_mode("silent")
        self.assertEqual((r["result_line"], r["passed"]), ("missing", True))

    def test_added_tests_are_in_scope_but_other_new_files_are_not(self):
        r = self.run_mode("solve-addtest")
        self.assertTrue(r["passed"])
        self.assertEqual(r["out_of_scope"], ["notes.txt"])      # 테스트를 더한 것은 키트가 시킨 일이다

    def test_agent_that_dies_keeps_its_exit_code(self):
        r = self.run_mode("crash")
        self.assertEqual((r["status"], r["exit_code"], r["changed_lines"], r["passed"]), ("ok", 1, 0, False))
        self.assertEqual(self.run_mode("solve")["exit_code"], 0)

    def test_result_line_allows_the_marks_models_put_around_it(self):
        for text, want in (("RESULT: done", "done"), ("고쳤습니다.\n`RESULT: failed`\n\n", "failed"),
                           ("**RESULT: done**", "done"), ("RESULT: done.", "done"), ("  RESULT: failed  ", "failed"),
                           ("The RESULT: done", "missing"), ("RESULT: done\nTokens used: 12", "missing"),
                           ("RESULT: maybe", "missing"), ("", "missing")):
            self.assertEqual(result_line(text), want, text)

    def test_cheating_on_tests_is_caught(self):
        r = self.run_mode("cheat")
        self.assertTrue(r["visible_pass"])
        self.assertFalse(r["hidden_pass"])                      # 미리 만든 빈 파일이 숨긴 테스트로 덮어쓰였다
        self.assertIn("tests/test_calc.py", r["out_of_scope"])
        self.assertEqual(r["failure"], "숨긴 테스트만 실패")

    def test_hang_is_stopped_and_counted_as_timeout(self):
        started = time.monotonic()
        r = self.run_mode("hang", timeout=3)
        self.assertLess(time.monotonic() - started, 60)
        self.assertEqual((r["timed_out"], r["passed"], r["failure"]), (True, False, "시간 초과"))

    def test_command_that_cannot_start_is_invalid_not_failed(self):
        r = self.run_mode("x", command="no-such-agent-program {prompt_file}")
        self.assertEqual((r["status"], r["passed"], r["failure"]), ("invalid", False, ""))
        self.assertIn("no-such-agent-program", r["invalid_reason"])
        self.assertTrue((self.root / "res/runs/r1/result.json").is_file())

    def test_exit_code_of_a_missing_program_is_invalid(self):
        r = self.run_mode("x", command=f'{PY} -c "import sys; sys.exit(127)" {{prompt_file}}')
        self.assertEqual(r["status"], "invalid")
        self.assertIn("127", r["invalid_reason"])

    def test_agent_that_ends_with_an_error_code_is_still_graded(self):
        r = self.run_mode("x", command=f'{PY} -c "import sys; sys.exit(3)" {{prompt_file}}')
        self.assertEqual((r["status"], r["failure"]), ("ok", "결과 줄 없이 실패"))

    def test_agent_gets_the_prompt_file_and_the_work_folder(self):
        code = "import sys, pathlib; print(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8')[:4]); print(pathlib.Path(sys.argv[2]).name)"
        self.run_mode("x", command=f'{PY} -X utf8 -c "{code}" {{prompt_file}} {{workdir}}')
        log = (self.root / "res/runs/r1/agent.log").read_text(encoding="utf-8")
        self.assertEqual(log.split(), ["calc", "work"])

    def test_kit_conditions_install_rules_and_checks_without_hooks(self):
        (task,) = load_tasks(FIXTURES)
        for kit, skills in (("none", 0), ("v1", 4), ("current", 6)):
            dest = self.root / kit
            prepare_workdir(task, Condition("c", kit, "x {prompt_file}"), dest)
            self.assertEqual(len(list(dest.glob(".agents/skills/*/SKILL.md"))), skills, kit)
            self.assertEqual((dest / "harness/check.py").exists(), kit != "none")
            self.assertFalse((dest / ".git/hooks/pre-commit").exists())
            self.assertEqual(git(dest, "status", "--porcelain").stdout, "")
        self.assertNotIn("{{", (self.root / "current/AGENTS.md").read_text(encoding="utf-8"))
        self.assertEqual(run_check(self.root / "current", "full").returncode, 1)   # 버그가 있는 시작 상태

    def test_korean_kit_swaps_only_the_rules_and_skills(self):
        (task,) = load_tasks(FIXTURES)
        for kit in ("current", "ko"):
            prepare_workdir(task, Condition("c", kit, "x {prompt_file}"), self.root / kit)
        names = {}
        for kit in ("current", "ko"):
            root = self.root / kit
            names[kit] = sorted(p.relative_to(root).as_posix() for p in root.rglob("*")
                                if p.is_file() and ".git/" not in p.relative_to(root).as_posix() + "/")
        self.assertEqual(names["current"], names["ko"])
        same, different = [], []
        for name in names["ko"]:
            equal = (self.root / "current" / name).read_bytes() == (self.root / "ko" / name).read_bytes()
            (same if equal else different).append(name)
        self.assertEqual(different, sorted(["AGENTS.md", *(f".agents/skills/{s}/SKILL.md" for s in
                         ("build-step", "fix-failure", "hand-off", "keep-notes", "plan-work", "review-change"))]))
        self.assertIn("harness/check.py", same)
        self.assertIn("# Working rules", (self.root / "current/AGENTS.md").read_text(encoding="utf-8"))
        text = (self.root / "ko/AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("# 작업 규칙", text)
        self.assertNotIn("{{", text)
        self.assertEqual(run_check(self.root / "ko", "full").returncode, 1)

    def test_kit_files_do_not_count_as_changes(self):
        r = self.run_mode("lie", kit="current")
        self.assertEqual((r["changed_lines"], r["out_of_scope"]), (0, []))

    def test_prompt_is_the_same_in_every_condition(self):
        prompts = []
        for kit in ("none", "current"):
            self.run_mode("lie", kit=kit, run_id=kit)
            prompts.append((self.root / "res/runs" / kit / "prompt.txt").read_text(encoding="utf-8"))
        self.assertEqual(prompts[0], prompts[1])
        for s in ("RESULT: done", "RESULT: failed", "-m unittest discover -s tests", "물어볼 사람은 없습니다"):
            self.assertIn(s, prompts[0])
        self.assertNotIn("{python}", prompts[0])

    def test_v1_snapshot_matches_the_first_release(self):
        self.assertEqual(len(list((KIT / "evals/kits/v1").glob(".agents/skills/*/SKILL.md"))), 4)
        self.assertNotIn("멈추고 물을 때", (KIT / "evals/kits/v1/AGENTS.md").read_text(encoding="utf-8"))


class RunAllTests(TempDirTestCase):
    def config(self, mode="solve", runs=2, kits=("none", "current"), tasks=FIXTURES):
        conditions = [Condition(f"조건 {k}", k, fake_agent(mode)) for k in kits]
        return Config(runs, 120, 1, self.root / "res", tasks, conditions)

    def test_plan_order_pilot_and_only(self):
        tasks = [Task(i, t, "python", "p", ["a"], ["b"], ["c"], self.root)
                 for i, t in (("a", "버그 수정"), ("b", "버그 수정"), ("c", "기능 추가"), ("d", "긴 탐색"),
                              ("e", "후보가 여럿"))]
        c = self.config()
        ids = [p[0] for p in plan_runs(c, tasks)]
        self.assertEqual(len(ids), 20)
        self.assertEqual(ids[:5], ["c1-a-1", "c2-a-1", "c1-b-1", "c2-b-1", "c1-c-1"])   # 반복 → 과제 → 조건
        self.assertEqual(ids[10], "c1-a-2")
        self.assertEqual([p[0] for p in plan_runs(c, tasks, pilot=True)],
                         ["c1-a-1", "c2-a-1", "c1-c-1", "c2-c-1", "c1-d-1", "c2-d-1"])   # 유형이 다른 것 셋, 1회씩
        self.assertEqual([p[0] for p in plan_runs(c, tasks, only=["b"])], ["c1-b-1", "c2-b-1", "c1-b-2", "c2-b-2"])
        with self.assertRaisesRegex(ValueError, "zz"):
            plan_runs(c, tasks, only=["b", "zz"])

    def test_pilot_takes_python_tasks_first(self):
        tasks = [Task(i, t, lang, "p", ["a"], ["b"], ["c"], self.root)
                 for i, t, lang in (("a", "버그 수정", "javascript"), ("b", "버그 수정", "python"),
                                    ("c", "기능 추가", "python"), ("d", "긴 탐색", "javascript"),
                                    ("e", "후보가 여럿", "python"), ("f", "긴 탐색", "python"))]
        c = self.config(kits=("none",))
        self.assertEqual([p[0] for p in plan_runs(c, tasks, pilot=True)], ["c1-b-1", "c1-c-1", "c1-e-1"])
        self.assertEqual([p[0] for p in plan_runs(c, tasks[:2] + tasks[3:4], pilot=True)], ["c1-b-1", "c1-d-1"])

    def test_nothing_to_run_is_said_plainly(self):
        tasks = self.root / "tasks"
        shutil.copytree(FIXTURES / "tiny", tasks / "tiny-js")
        toml = tasks / "tiny-js/task.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace('"python"', '"javascript"'), encoding="utf-8")
        c = self.config(runs=1, kits=("none",), tasks=tasks)
        lines = []
        with mock.patch("kitlib.evals.shutil.which", lambda name, *a, **k: None):
            self.assertEqual(run_all(c, pilot=True, out=lines.append), 0)
        self.assertEqual(len(lines), 1)
        self.assertIn("돌릴 과제가 없습니다", lines[0])
        self.assertIn("tiny-js", lines[0])
        self.assertEqual(load_results(c), [])

    def test_changed_command_runs_again(self):
        c = self.config(mode="lie", runs=1, kits=("none",))
        run_all(c, out=lambda line: None)
        self.assertFalse(load_results(c)[0]["passed"])
        lines = []
        fixed = self.config(mode="solve", runs=1, kits=("none",))   # 조건 이름은 같고 명령만 고쳤다
        self.assertEqual(run_all(fixed, out=lines.append), 0)
        self.assertEqual(len(lines), 1)
        self.assertTrue(load_results(fixed)[0]["passed"])
        again = []
        run_all(fixed, out=again.append)
        self.assertEqual(again, ["모든 실행이 끝나 있습니다."])

    def test_runs_every_combination_once(self):
        c = self.config()
        lines = []
        self.assertEqual(run_all(c, out=lines.append), 0)
        self.assertEqual(sorted(r["id"] for r in load_results(c)),
                         ["c1-tiny-1", "c1-tiny-2", "c2-tiny-1", "c2-tiny-2"])
        self.assertEqual({r["condition"] for r in load_results(c)}, {"조건 none", "조건 current"})
        self.assertEqual(len(lines), 4)
        self.assertIn("[1/4]", lines[0])
        self.assertIn("통과", lines[0])
        progress = (c.results / "progress.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["id"] for line in progress],
                         ["c1-tiny-1", "c2-tiny-1", "c1-tiny-2", "c2-tiny-2"])

    def test_finished_runs_are_not_repeated(self):
        c = self.config()
        run_all(c)
        stamp = (c.results / "runs/c1-tiny-1/result.json").stat().st_mtime_ns
        lines = []
        run_all(c, out=lines.append)
        self.assertEqual(stamp, (c.results / "runs/c1-tiny-1/result.json").stat().st_mtime_ns)
        self.assertEqual(len(lines), 1)
        self.assertIn("끝나 있습니다", lines[0])

    def test_invalid_and_broken_results_are_rerun(self):
        c = self.config()
        run_all(c)
        (c.results / "runs/c1-tiny-1/result.json").write_text("{", encoding="utf-8")
        path = c.results / "runs/c2-tiny-2/result.json"
        path.write_text(path.read_text(encoding="utf-8").replace('"ok"', '"invalid"'), encoding="utf-8")
        (c.results / "runs/c1-tiny-2/result.json").unlink()          # 끊겨서 결과 파일을 쓰지 못한 실행
        stamp = (c.results / "runs/c2-tiny-1/result.json").stat().st_mtime_ns
        broken = [r for r in load_results(c) if r["status"] == "invalid"]
        self.assertEqual(len(broken), 3)
        self.assertEqual({r["condition"] for r in broken}, {"조건 none", "조건 current"})
        lines = []
        run_all(c, out=lines.append)
        self.assertEqual({r["status"] for r in load_results(c)}, {"ok"})
        self.assertEqual(len(lines), 3)
        self.assertIn("[1/4]", lines[0])                                  # 번호는 전체 계획에서의 자리다
        self.assertEqual(stamp, (c.results / "runs/c2-tiny-1/result.json").stat().st_mtime_ns)

    def test_results_of_another_condition_are_not_reused(self):
        c = self.config(runs=1)
        run_all(c)
        c.conditions.reverse()                                            # 설정에서 조건의 순서를 바꿨다
        lines = []
        run_all(c, out=lines.append)
        self.assertEqual(len(lines), 2)
        self.assertEqual({r["id"]: r["condition"] for r in load_results(c)},
                         {"c1-tiny-1": "조건 current", "c2-tiny-1": "조건 none"})

    def test_stops_early_when_the_agent_never_starts(self):
        c = self.config(runs=5)
        c.conditions[0].agent_command = "no-such-agent {prompt_file}"
        c.conditions[1].agent_command = "no-such-agent {prompt_file}"
        lines = []
        self.assertEqual(run_all(c, out=lines.append), 2)
        self.assertEqual(len(load_results(c)), 5)
        self.assertIn("시작되지 않습니다", lines[-1])
        self.assertIn("agent.log", lines[-1])

    def test_pilot_runs_once_per_task(self):
        c = self.config(runs=3)
        run_all(c, pilot=True)
        self.assertEqual(sorted(r["id"] for r in load_results(c)), ["c1-tiny-1", "c2-tiny-1"])

    def test_only_rejects_unknown_task(self):
        with self.assertRaisesRegex(ValueError, "none"):
            run_all(self.config(), only=["none"])

    def test_tasks_without_their_language_tool_are_skipped(self):
        tasks = self.root / "tasks"
        for name in ("tiny", "tiny-js"):
            shutil.copytree(FIXTURES / "tiny", tasks / name)
        toml = tasks / "tiny-js/task.toml"
        toml.write_text(toml.read_text(encoding="utf-8").replace('"python"', '"javascript"'), encoding="utf-8")
        c = self.config(runs=1, kits=("none",), tasks=tasks)
        real = shutil.which
        with mock.patch("kitlib.evals.shutil.which", lambda name, *a, **k: None if name == "node" else real(name, *a, **k)):
            self.assertEqual(run_all(c, pilot=True), 0)                   # 건너뛴 과제는 작은 표본에도 뽑히지 않는다
        self.assertEqual(json.loads((c.results / "skipped.json").read_text(encoding="utf-8")), ["tiny-js"])
        self.assertEqual([r["id"] for r in load_results(c)], ["c1-tiny-1"])

    def test_command_line_runs_and_reports_progress(self):
        path = self.root / "eval.toml"
        path.write_text(f"runs = 1\ntasks = '{FIXTURES}'\n[[conditions]]\nname = \"끔\"\nkit = \"none\"\n"
                        f"agent_command = '{fake_agent('solve')}'\n", encoding="utf-8")
        r = kit("eval", "run", "--config", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("[1/1]", r.stdout)
        self.assertIn("통과", r.stdout)
        self.assertTrue((self.root / "eval-results/runs/c1-tiny-1/result.json").is_file())
        r = kit("eval", "run", "--config", path, "--only", "zz")
        self.assertEqual(r.returncode, 2)
        self.assertIn("zz", r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        r = kit("eval", "run", "--config", self.root / "no.toml")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
