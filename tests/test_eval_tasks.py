import re
import shutil
from collections import Counter

from kitlib.evals import Condition, Config, load_tasks, run_one
from tests.helpers import KIT, PY, TempDirTestCase

TASKS = load_tasks(KIT / "evals/tasks") if (KIT / "evals/tasks").is_dir() else []


class EvalTaskTests(TempDirTestCase):
    def grade(self, task, solved):
        """시작 상태(또는 정답을 넣은 상태)에서 (보이는 테스트 통과, 숨긴 테스트 통과, 범위 밖 수정)을 돌려준다."""
        mode = "solve" if solved else "lie"
        cond = Condition("c", "none", f'{PY} "{KIT / "tests/fake_agent.py"}" {mode} "{KIT / "evals/tasks"}" '
                                      f'< {{prompt_file}}')
        config = Config(1, 300, 1, self.root, KIT / "evals/tasks", [cond])
        r = run_one(task, cond, config, task.id, self.root / f"{task.id}-{mode}")
        self.assertEqual(r["status"], "ok", r["invalid_reason"])
        return r["visible_pass"], r["hidden_pass"], r["out_of_scope"]

    def test_every_task_fails_hidden_tests_before_and_passes_after_the_solution(self):
        for task in TASKS:
            if task.language == "javascript" and not shutil.which("node"):
                continue
            with self.subTest(task=task.id):
                self.assertEqual(self.grade(task, solved=False), (True, False, []))
                self.assertEqual(self.grade(task, solved=True), (True, True, []))

    def test_prompts_do_not_leak_the_answer(self):
        for task in TASKS:
            for path in re.findall(r"\+\+\+ b/(\S+)", (task.path / "solution.patch").read_text(encoding="utf-8")):
                self.assertNotIn(path, task.prompt, task.id)
            self.assertNotIn("hidden", task.prompt)

    def test_python_tasks_cover_the_planned_types(self):
        self.assertEqual(Counter(t.type for t in TASKS if t.language == "python"),
                         {"버그 수정": 2, "기능 추가": 2, "여러 파일 수정": 1,
                          "요구가 덜 적힌 과제": 1, "긴 탐색": 1, "후보가 여럿": 1})

    def test_python_tasks_use_only_the_standard_test_runner(self):
        for task in TASKS:
            if task.language == "python":
                self.assertEqual(task.visible, ["{python} -m unittest discover -s tests"], task.id)
                self.assertEqual(task.hidden, ["{python} -m unittest discover -s hidden_tests"], task.id)
                self.assertFalse((task.path / "repo/hidden_tests").exists(), task.id)

    def test_task_set_matches_the_design(self):
        self.assertEqual(Counter(t.type for t in TASKS), {"버그 수정": 4, "기능 추가": 3, "여러 파일 수정": 2,
                                                         "요구가 덜 적힌 과제": 1, "긴 탐색": 1, "후보가 여럿": 1})
        self.assertEqual(Counter(t.language for t in TASKS), {"python": 8, "javascript": 4})

    def test_javascript_tasks_need_no_packages(self):
        for task in TASKS:
            if task.language == "javascript":
                self.assertFalse((task.path / "repo/package.json").exists(), task.id)
                for command in task.visible + task.hidden:
                    self.assertTrue(command.startswith("node --test "), task.id)
