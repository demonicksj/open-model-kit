import os
import shutil
from unittest import mock

from kitlib.project import KIT_VERSION
from tests.helpers import TempDirTestCase, git, git_init, kit


class EndToEndTests(TempDirTestCase):
    def test_commit_gate_end_to_end(self):
        root = self.root / "한글 프로젝트"
        (root / "tests").mkdir(parents=True)
        (root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
        (root / "tests/__init__.py").write_text("")
        (root / "tests/test_calc.py").write_text(
            "import unittest\nfrom calc import add\n"
            "class T(unittest.TestCase):\n    def test_add(self): self.assertEqual(add(2, 3), 5)\n")
        git_init(root)
        self.assertEqual(kit("init", root, "--yes").returncode, 0)
        git(root, "add", "-A")

        blocked = git(root, "commit", "-m", "bad")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertIn("실패한 명령:", blocked.stdout + blocked.stderr)

        (root / "calc.py").write_text("def add(a, b):\n    return a + b\n")
        git(root, "add", "-A")
        self.assertEqual(git(root, "commit", "-m", "good").returncode, 0)

        (root / "harness/check.toml").write_text("full = []\n", encoding="utf-8")
        git(root, "add", "-A")
        self.assertNotEqual(git(root, "commit", "-m", "weaken").returncode, 0)

    def test_commit_gate_works_in_subfolder(self):
        top = self.root; root = top / "app 하위"; root.mkdir()
        git_init(top)
        self.assertEqual(kit("init", root, "--yes").returncode, 0)
        toml = root / "harness/check.toml"
        toml.write_text('full = ["{python} gate.py"]\n', encoding="utf-8")
        (root / "gate.py").write_text("raise SystemExit(1)\n")
        git(top, "add", "-A")
        self.assertNotEqual(git(top, "commit", "-m", "bad").returncode, 0)
        (root / "gate.py").write_text("raise SystemExit(0)\n")
        git(top, "add", "-A")
        self.assertEqual(git(top, "commit", "-m", "good").returncode, 0)
        toml.write_text("full = []\n", encoding="utf-8")
        self.assertNotEqual(git(top, "commit", "-am", "weaken").returncode, 0)

    def test_unconfigured_project_can_make_first_commit(self):
        root = self.root
        git_init(root)
        kit("init", root, "--yes"); git(root, "add", "-A")
        r = git(root, "commit", "-m", "first")
        self.assertEqual(r.returncode, 0)
        self.assertIn("설정 필요", r.stdout + r.stderr)

    def test_update_then_human_commit(self):
        root = self.root
        git_init(root)
        kit("init", root, "--yes"); git(root, "add", "-A"); git(root, "commit", "-m", "first")
        manifest = root / "harness/.kit-manifest.json"
        manifest.write_text(manifest.read_text(encoding="utf-8").replace(f'"{KIT_VERSION}"', '"0.0.9"'), encoding="utf-8")
        git(root, "commit", "-qam", "old", "--no-verify")
        self.assertIn("KIT_ALLOW_PROTECTED=1", kit("update", root).stdout)
        self.assertNotEqual(git(root, "commit", "-am", "agent").returncode, 0)
        with mock.patch.dict(os.environ, {"KIT_ALLOW_PROTECTED": "1"}):
            self.assertEqual(git(root, "commit", "-am", "human").returncode, 0)

    def gated(self, root):
        """gate.py의 종료 코드로 통과와 실패를 정하는 프로젝트를 설치한다."""
        root.mkdir(exist_ok=True)
        (root / "gate.py").write_text("raise SystemExit(0)\n")
        self.assertEqual(kit("init", root, "--yes").returncode, 0)
        (root / "harness/check.toml").write_text('full = ["{python} gate.py"]\n', encoding="utf-8")

    def commit(self, top, *args):
        git(top, "add", "-A")
        return git(top, "commit", "-m", "x", *args)

    def test_deleting_the_check_script_is_blocked(self):
        for target in ("harness", "harness/check.py"):
            with self.subTest(target):
                root = self.root / target.replace("/", "-")
                root.mkdir(); git_init(root); self.gated(root)
                self.assertEqual(self.commit(root).returncode, 0)
                path = root / target
                shutil.rmtree(path) if path.is_dir() else path.unlink()
                r = self.commit(root)
                self.assertNotEqual(r.returncode, 0)
                self.assertIn("harness/check.py", r.stderr)

    def test_branch_without_the_kit_can_commit(self):
        git_init(self.root)
        (self.root / "a.txt").write_text("1")
        self.commit(self.root)
        git(self.root, "switch", "-c", "with-kit")
        self.gated(self.root / "app")
        self.assertEqual(self.commit(self.root).returncode, 0)
        git(self.root, "switch", "-")
        shutil.rmtree(self.root / "app", ignore_errors=True)
        (self.root / "a.txt").write_text("2")
        self.assertEqual(self.commit(self.root).returncode, 0)

    def test_every_project_in_the_repository_is_gated(self):
        git_init(self.root)
        self.gated(self.root / "app"); self.gated(self.root / "web")
        self.assertEqual(self.commit(self.root).returncode, 0)
        for name in ("app", "web"):
            (self.root / name / "gate.py").write_text("raise SystemExit(1)\n")
            self.assertNotEqual(self.commit(self.root).returncode, 0, name)
            (self.root / name / "gate.py").write_text("raise SystemExit(0)\n")

    def test_linked_worktree_subfolder_is_protected(self):
        top = self.root / "main"; top.mkdir(); git_init(top)
        self.gated(top / "app")
        self.assertEqual(self.commit(top).returncode, 0)
        git(top, "worktree", "add", "../linked")
        linked = self.root / "linked"
        (linked / "app/gate.py").write_text("raise SystemExit(0)  # ok\n")
        r = self.commit(linked)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("경고", r.stdout + r.stderr)
        (linked / "app/harness/check.toml").write_text("full = []\n", encoding="utf-8")
        self.assertNotEqual(self.commit(linked).returncode, 0)

    def test_printed_block_works_inside_an_existing_hook(self):
        git_init(self.root)
        hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho mine\nexit 0\n", encoding="utf-8", newline="\n")
        out = kit("init", self.root, "--yes").stdout
        block = out[out.index("# open-model-kit begin"):]
        first, rest = hook.read_text(encoding="utf-8").split("\n", 1)
        hook.write_text(f"{first}\n{block}{rest}", encoding="utf-8", newline="\n")
        (self.root / "gate.py").write_text("raise SystemExit(0)\n")
        (self.root / "harness/check.toml").write_text('full = ["{python} gate.py"]\n', encoding="utf-8")
        r = self.commit(self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("mine", r.stdout + r.stderr)
        (self.root / "gate.py").write_text("raise SystemExit(1)\n")
        self.assertNotEqual(self.commit(self.root).returncode, 0)

    def test_rewriting_the_check_script_is_blocked(self):
        git_init(self.root); self.gated(self.root)
        self.assertEqual(self.commit(self.root).returncode, 0)
        (self.root / "harness/check.py").write_text("raise SystemExit(0)\n")
        (self.root / "gate.py").write_text("raise SystemExit(1)\n")
        self.assertNotEqual(self.commit(self.root).returncode, 0)
        git(self.root, "reset", "-q")                                    # 담지 않고 바꾸기만 한 경우
        git(self.root, "add", "gate.py")
        self.assertNotEqual(git(self.root, "commit", "-m", "x").returncode, 0)

    def test_notes_do_not_block_or_enter_a_commit(self):
        git_init(self.root); self.gated(self.root)
        self.assertEqual(self.commit(self.root).returncode, 0)
        (self.root / ".agents/notes/work.md").write_text("메모", encoding="utf-8")
        (self.root / "a.txt").write_text("a", encoding="utf-8")
        self.assertEqual(self.commit(self.root).returncode, 0)
        self.assertNotIn("work.md", git(self.root, "ls-files").stdout)
