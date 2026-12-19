import json
import os
import subprocess
import sys
from unittest import mock

from kitlib.project import HOOK_MARK, MANIFEST, find_python, init, suggest_commands
from tests.helpers import KIT, TEMPLATE, TempDirTestCase, capture, git, git_init, kit, load_check

YES, NO = (lambda q: True), (lambda q: False)


class InitTests(TempDirTestCase):
    def test_find_python_skips_broken_launcher(self):
        def run(cmd, **kw):
            if cmd[0] == "missing":
                raise FileNotFoundError
            return subprocess.CompletedProcess(cmd, 0 if cmd[0] == "good" else 49)
        self.assertEqual(find_python(("missing", "stub", "good"), run=run), "good")

    def test_find_python_looks_only_in_path(self):
        # Windows는 실행 중인 Python의 폴더를 PATH보다 먼저 찾으므로 이름만으로는 속을 수 있다
        with mock.patch.dict(os.environ, {"PATH": str(self.root)}):
            self.assertEqual(find_python(("python",)), f'"{sys.executable}"')

    def test_installs_files_and_fills_check_command(self):
        self.assertEqual(init(self.root, YES), 0)
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("{{", text)
        self.assertIn("harness/check.py full", text)
        manifest = json.loads((self.root / MANIFEST).read_text(encoding="utf-8"))
        self.assertIn(".agents/skills/plan-work/SKILL.md", manifest["files"])
        self.assertNotIn("harness/check.toml", manifest["files"])
        self.assertFalse(list(self.root.rglob("__pycache__")))

    def test_existing_files_are_kept_and_reported(self):
        (self.root / "AGENTS.md").write_text("mine", encoding="utf-8")
        out = capture(init, self.root, YES)        # helpers: 표준 출력을 돌려줌
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), "mine")
        self.assertIn("AGENTS.md", out)

    def test_suggests_node_commands(self):
        (self.root / "package.json").write_text('{"scripts":{"lint":"eslint .","test":"node --test"}}')
        self.assertEqual(suggest_commands(self.root), (["npm run lint"], ["npm run lint", "npm test"]))

    def test_ignores_npm_placeholder_test(self):
        (self.root / "package.json").write_text(
            '{"scripts":{"test":"echo \\"Error: no test specified\\" && exit 1"}}')
        self.assertEqual(suggest_commands(self.root), ([], []))

    def test_suggests_python_commands(self):
        (self.root / "pyproject.toml").write_text("[tool.ruff]\n[tool.pytest.ini_options]\n")
        self.assertEqual(suggest_commands(self.root),
                         (["{python} -m ruff check ."], ["{python} -m ruff check .", "{python} -m pytest -q"]))

    def test_suggests_unittest_when_only_tests_folder(self):
        (self.root / "tests").mkdir(); (self.root / "tests/test_a.py").write_text("")
        cmd = "{python} -m unittest discover -s tests"
        self.assertEqual(suggest_commands(self.root), ([cmd], [cmd]))

    def test_suggests_pytest_for_pytest_style_files(self):
        (self.root / "tests/unit").mkdir(parents=True)
        (self.root / "tests/unit/test_a.py").write_text("def test_a():\n    assert True\n")
        cmd = "{python} -m pytest -q"
        self.assertEqual(suggest_commands(self.root), ([cmd], [cmd]))

    def test_empty_checks_are_not_called_a_gate(self):
        git_init(self.root)
        out = capture(init, self.root, YES)
        self.assertIn("아직 아무것도 검사하지 않습니다", out)
        (self.root / "package.json").write_text('{"scripts":{"test":"node --test"}}')
        out = capture(init, self.root, YES)          # 비어 있으면 다시 제안한다
        self.assertEqual(load_check().load_config(self.root / "harness/check.toml").full, ["npm test"])
        self.assertNotIn("아직 아무것도", out)

    def test_declining_the_gate_is_confirmed(self):
        self.assertIn("커밋 관문을 설치하지 않았습니다", capture(init, self.root, NO))

    def test_declined_suggestion_leaves_commands_empty(self):
        (self.root / "package.json").write_text('{"scripts":{"test":"node --test"}}')
        init(self.root, NO)
        cfg = load_check().load_config(self.root / "harness/check.toml")
        self.assertEqual((cfg.quick, cfg.full), ([], []))

    def test_hook_is_installed_only_with_consent(self):
        git(self.root, "init"); hook = self.root / ".git/hooks/pre-commit"
        init(self.root, NO);  self.assertFalse(hook.exists())
        init(self.root, YES); self.assertIn(HOOK_MARK, hook.read_text(encoding="utf-8"))
        self.assertNotIn(b"\r\n", hook.read_bytes())

    def test_foreign_hook_is_not_touched(self):
        git(self.root, "init"); hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True); hook.write_text("#!/bin/sh\necho mine\n")
        out = capture(init, self.root, YES)
        self.assertEqual(hook.read_text(), "#!/bin/sh\necho mine\n")
        self.assertIn("harness/check.py", out)     # 추가할 줄을 알려 줌

    def test_without_git_explains_how_to_add_gate(self):
        self.assertIn("git init", capture(init, self.root, YES))

    def test_missing_folder_is_reported(self):
        out = capture(init, self.root / "no-such", YES)
        self.assertIn("no-such", out)
        self.assertFalse((self.root / "no-such").exists())

    def test_running_again_keeps_user_edits_and_installed_hashes(self):
        init(self.root, YES)
        before = (self.root / MANIFEST).read_text(encoding="utf-8")
        (self.root / "AGENTS.md").write_text("mine", encoding="utf-8")
        self.assertEqual(init(self.root, YES), 0)
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), "mine")
        self.assertEqual((self.root / MANIFEST).read_text(encoding="utf-8"), before)

    def test_second_folder_gets_its_own_gate(self):
        git_init(self.root)
        for name in ("app", "web"):
            (self.root / name).mkdir()
            init(self.root / name, YES)
        text = (self.root / ".git/hooks/pre-commit").read_text(encoding="utf-8")
        self.assertEqual((text.count("cd app "), text.count("cd web ")), (1, 1))
        self.assertEqual(text.count("#!/bin/sh"), 1)

    def test_running_again_keeps_lines_added_to_the_hook(self):
        git_init(self.root)
        init(self.root, YES)
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text(hook.read_text(encoding="utf-8") + "echo mine\n", encoding="utf-8", newline="\n")
        before = hook.read_text(encoding="utf-8")
        init(self.root, YES)
        self.assertEqual(hook.read_text(encoding="utf-8"), before)

    def test_teammate_install_does_not_change_committed_files(self):
        # 먼저 설치한 사람과 Python 이름, 키트 버전이 다른 PC
        with mock.patch("kitlib.project.find_python", return_value="py"):
            init(self.root, YES)
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with (mock.patch("kitlib.project.find_python", return_value="python"),
              mock.patch("kitlib.project.KIT_VERSION", "9.9.9")):
            out = capture(init, self.root, YES)
        self.assertEqual({p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}, before)
        self.assertNotIn("그대로 둠", out)

    def test_broken_manifest_is_explained(self):
        init(self.root, YES)
        (self.root / MANIFEST).write_text("<<<<<<< HEAD\n", encoding="utf-8")
        for command in ("init", "update"):
            r = kit(command, self.root)
            self.assertEqual(r.returncode, 1)
            self.assertIn(MANIFEST, r.stdout)
            self.assertNotIn("Traceback", r.stderr)

    def test_closed_input_means_no(self):
        (self.root / "package.json").write_text('{"scripts":{"test":"node --test"}}')
        self.assertEqual(kit("init", self.root).returncode, 0)
        self.assertEqual(load_check().load_config(self.root / "harness/check.toml").full, [])

    def test_old_python_gets_a_clear_message(self):
        for script in (TEMPLATE / "harness/check.py", KIT / "kit.py"):
            # tomllib이 없는 Python 3.10을 흉내 낸다
            code = "import runpy, sys; sys.modules['tomllib'] = None; runpy.run_path(sys.argv[1], run_name='__main__')"
            r = subprocess.run([sys.executable, "-c", code, str(script)], capture_output=True, encoding="utf-8")
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertIn("Python 3.11 이상", r.stdout + r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_notes_are_not_tracked_by_git(self):
        git_init(self.root)
        capture(init, self.root, YES)
        (self.root / ".agents/notes/work.md").write_text("메모", encoding="utf-8")
        status = git(self.root, "status", "--porcelain", "--untracked-files=all").stdout
        self.assertNotIn("work.md", status)
        self.assertIn(".agents/notes/.gitignore", status)

    def test_existing_notes_ignore_file_is_kept(self):
        path = self.root / ".agents/notes/.gitignore"
        path.parent.mkdir(parents=True)
        path.write_text("mine\n", encoding="utf-8")
        capture(init, self.root, YES)
        self.assertEqual(path.read_text(encoding="utf-8"), "mine\n")
