import tempfile
from pathlib import Path

from tests.helpers import PY, TempDirTestCase, git, make_project, make_repo, run_check

OK_CMD = f'{PY} -c "print(1)"'


class GuardTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        make_project(self.root, full=[OK_CMD])
        (self.root / "tests").mkdir()
        (self.root / "tests/test_한글.py").write_text("def test_a():\n    assert 1\n", encoding="utf-8")
        make_repo(self.root)

    def test_clean_repo_passes_without_warning(self):
        r = run_check(self.root)
        self.assertEqual(r.returncode, 0)
        self.assertNotIn("경고", r.stdout)

    def test_modified_protected_file_fails(self):
        (self.root / "harness/check.toml").write_text("full = []\n", encoding="utf-8")
        r = run_check(self.root)
        self.assertEqual(r.returncode, 1)          # 명령을 비워도 2가 아니라 1
        self.assertIn("harness/check.toml", r.stdout)
        self.assertIn("KIT_ALLOW_PROTECTED", r.stdout)

    def test_emptying_protected_list_is_still_caught(self):
        (self.root / "harness/check.toml").write_text("full = []\nprotected = []\n", encoding="utf-8")
        self.assertEqual(run_check(self.root).returncode, 1)

    def test_agent_is_told_not_to_revert_user_settings(self):
        (self.root / "harness/check.toml").write_text("full = ['cd .']\n", encoding="utf-8")
        out = run_check(self.root).stdout
        self.assertIn("직접 고치지 않았다면", out)
        self.assertIn("사용자에게", out)

    def test_human_override_allows_protected_change(self):
        with (self.root / "harness/check.toml").open("a", encoding="utf-8") as f:
            f.write("# note\n")
        self.assertEqual(run_check(self.root, env={"KIT_ALLOW_PROTECTED": "1"}).returncode, 0)

    def test_new_file_under_protected_path_is_allowed(self):
        (self.root / "harness/new.txt").write_text("x")
        git(self.root, "add", "-A")
        self.assertEqual(run_check(self.root).returncode, 0)

    def test_deleted_test_file_warns(self):
        (self.root / "tests/test_한글.py").unlink()
        r = run_check(self.root)
        self.assertEqual(r.returncode, 0)
        self.assertIn("경고: 테스트 파일이 지워졌습니다: tests/test_한글.py", r.stdout)

    def test_added_skip_marker_warns(self):
        p = self.root / "tests/test_한글.py"
        p.write_text("import pytest\n@pytest.mark.skip\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertIn("경고: 건너뛰는 테스트가 1개 늘었습니다", run_check(self.root).stdout)

    def test_other_ways_to_skip_tests_warn(self):
        path = self.root / "tests/a.test.js"
        path.write_text("test('a', run)\n"); git(self.root, "add", "-A"); git(self.root, "commit", "-m", "js")
        for line in ("test.only('a', run)", "test('a', {skip: true}, run)", "self.skipTest('x')",
                     "@unittest.expectedFailure", "@pytest.mark.xfail"):
            path.write_text(line + "\n")
            self.assertIn("건너뛰는 테스트가 1개", run_check(self.root).stdout, line)

    def test_renamed_test_is_not_reported_as_deleted(self):
        git(self.root, "mv", "tests/test_한글.py", "tests/test_새 이름.py")
        self.assertNotIn("경고", run_check(self.root).stdout)

    def test_renamed_protected_file_fails(self):
        (self.root / "harness/extra.txt").write_text("x\n" * 5)
        git(self.root, "add", "-A"); git(self.root, "commit", "-m", "extra")
        git(self.root, "mv", "harness/extra.txt", "extra.txt")
        r = run_check(self.root)
        self.assertEqual(r.returncode, 1)
        self.assertIn("harness/extra.txt", r.stdout)

    def test_quick_does_not_inspect_git(self):
        make_project(self.root, quick=[OK_CMD], full=[OK_CMD])     # 보호 경로를 바꾼 상태
        self.assertEqual(run_check(self.root, "quick").returncode, 0)
        self.assertEqual(run_check(self.root, "full").returncode, 1)

    def test_no_git_or_no_commit_is_not_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            make_project(root, full=[OK_CMD])
            self.assertEqual(run_check(root).returncode, 0)
            git(root, "init")
            self.assertEqual(run_check(root).returncode, 0)


class CommitModeTests(TempDirTestCase):
    """커밋 훅이 쓰는 commit 모드: 작업 폴더가 아니라 커밋될 내용을 기준으로 본다."""

    def setUp(self):
        super().setUp()
        make_project(self.root, full=[OK_CMD])
        for name in ("a.txt", "b.txt"):
            (self.root / name).write_text("1\n")
        make_repo(self.root)

    def test_staged_file_that_differs_from_folder_is_blocked(self):
        path = self.root / "a.txt"
        path.write_text("bad\n"); git(self.root, "add", "-A")
        path.write_text("good\n")
        r = run_check(self.root, "commit")
        self.assertEqual(r.returncode, 1)
        self.assertIn("a.txt", r.stdout)
        self.assertIn("git add", r.stdout)
        git(self.root, "add", "-A")
        self.assertEqual(run_check(self.root, "commit").returncode, 0)

    def test_staged_protected_change_is_caught_after_folder_is_restored(self):
        path = self.root / "harness/check.toml"
        original = path.read_text(encoding="utf-8")
        path.write_text("full = []\n", encoding="utf-8"); git(self.root, "add", "-A")
        path.write_text(original, encoding="utf-8")
        self.assertEqual(run_check(self.root, "commit").returncode, 1)

    def test_unstaged_protected_change_is_caught(self):
        (self.root / "harness/check.toml").write_text("full = []\n", encoding="utf-8")
        r = run_check(self.root, "commit")
        self.assertEqual(r.returncode, 1)
        self.assertIn("harness/check.toml", r.stdout)

    def test_unrelated_unstaged_change_is_allowed(self):
        (self.root / "a.txt").write_text("2\n"); git(self.root, "add", "-A")
        (self.root / "b.txt").write_text("2\n")
        self.assertEqual(run_check(self.root, "commit").returncode, 0)

    def test_unreadable_git_state_blocks_the_commit(self):
        with tempfile.TemporaryDirectory() as d:
            make_project(Path(d), full=[OK_CMD])
            self.assertEqual(run_check(Path(d), "commit").returncode, 1)
