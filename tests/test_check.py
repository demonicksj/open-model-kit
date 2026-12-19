import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from tests.helpers import KIT, PY, TempDirTestCase, load_check, make_project, run_check


class CheckCommandTests(TempDirTestCase):
    def test_pass_returns_0(self):
        make_project(self.root, full=[f'{PY} -c "print(1)"'])
        r = run_check(self.root)
        self.assertEqual(r.returncode, 0)
        self.assertIn("통과", r.stdout)

    def test_failure_shows_command_error_and_next_action(self):
        make_project(self.root, full=[f'{PY} -c "raise SystemExit(\'BOOM\')"'])
        r = run_check(self.root)
        self.assertEqual(r.returncode, 1)
        for text in ("BOOM", "실패한 명령:", "다음 행동:", "fix-failure"):
            self.assertIn(text, r.stdout)

    def test_stops_at_first_failure(self):
        make_project(self.root, full=[f'{PY} -c "raise SystemExit(3)"', f'{PY} -c "print(\'SECOND\')"'])
        self.assertNotIn("SECOND", run_check(self.root).stdout)

    def test_long_output_is_trimmed_to_tail(self):
        make_project(self.root, full=[f'{PY} -c "[print(\'line\', i) for i in range(5000)]; raise SystemExit(1)"'])
        out = run_check(self.root).stdout
        self.assertIn("line 4999", out)
        self.assertNotIn("line 100\n", out)
        self.assertLess(len(out), 5000)

    def test_quick_and_full_run_their_own_commands(self):
        make_project(self.root, quick=[f'{PY} -c "print(1)"'], full=[f'{PY} -c "raise SystemExit(1)"'])
        self.assertEqual(run_check(self.root, "quick").returncode, 0)
        self.assertEqual(run_check(self.root, "full").returncode, 1)

    def test_empty_commands_return_2(self):
        make_project(self.root)
        r = run_check(self.root)
        self.assertEqual(r.returncode, 2)
        self.assertIn("설정 필요", r.stdout)

    def test_missing_or_broken_config_returns_1(self):
        make_project(self.root)
        (self.root / "harness/check.toml").write_text("full = [", encoding="utf-8")
        self.assertEqual(run_check(self.root).returncode, 1)
        (self.root / "harness/check.toml").unlink()
        self.assertEqual(run_check(self.root).returncode, 1)

    def test_config_with_bom_is_accepted(self):
        make_project(self.root, quick=["cd ."])
        path = self.root / "harness/check.toml"
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8-sig")
        self.assertEqual(run_check(self.root, "quick").returncode, 0)

    def test_git_env_is_not_leaked(self):
        make_project(self.root, full=[f'{PY} -c "import os; raise SystemExit(\'GIT_INDEX_FILE\' in os.environ)"'])
        self.assertEqual(run_check(self.root, env={"GIT_INDEX_FILE": "x"}).returncode, 0)

    def test_timeout_kills_child_processes(self):
        # child.py는 4초 뒤 alive.txt를 쓴다. parent.py는 child.py를 띄우고 기다린다.
        (self.root / "child.py").write_text("import time; time.sleep(4); open('alive.txt','w').close()")
        (self.root / "parent.py").write_text("import subprocess,sys; subprocess.run([sys.executable,'child.py'])")
        make_project(self.root, full=[f"{PY} parent.py"], timeout=1)
        r = run_check(self.root)
        self.assertEqual(r.returncode, 1)
        self.assertIn("시간 초과", r.stdout)
        time.sleep(4.5)
        self.assertFalse((self.root / "alive.txt").exists())

    def test_background_process_does_not_block(self):
        (self.root / "bg.py").write_text(
            "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(8)'])")
        start = time.monotonic()
        times, failure = load_check().run_commands([f"{PY} bg.py"], str(self.root), 20)
        self.assertIsNone(failure)
        self.assertLess(time.monotonic() - start, 6)

    @unittest.skipUnless(os.name == "nt", "Windows 전용")
    def test_korean_windows_errors_are_readable(self):
        self.assertEqual(load_check().decode(b"\xb3\xbb\xba\xce"), "내부")
        make_project(self.root, full=["no-such-cmd-xyz"])
        out = run_check(self.root).stdout
        self.assertIn("no-such-cmd-xyz", out)
        self.assertNotIn("\ufffd", out)

    def test_mixed_encodings_are_readable(self):
        # npm처럼 UTF-8을 내는 프로그램과 CP949를 내는 cmd의 오류가 한 출력에 섞인다
        text = load_check().decode("사용자 저장 실패\n".encode("utf-8") + "내부 또는 외부 명령\n".encode("cp949"))
        self.assertEqual(text, "사용자 저장 실패\n내부 또는 외부 명령\n")

    def test_python_settings_are_not_hidden(self):
        # PYTHONUTF8을 켜면 encoding을 빠뜨린 open()이 검사에서만 통과한다
        make_project(self.root, full=[f'{PY} -c "import sys; print(\'한글\'); raise SystemExit(sys.flags.utf8_mode + 1)"'])
        out = run_check(self.root).stdout
        self.assertIn("한글", out)
        make_project(self.root, full=[f'{PY} -c "import sys; raise SystemExit(sys.flags.utf8_mode)"'])
        self.assertEqual(run_check(self.root).returncode, 0)

    def test_trimmed_output_says_so(self):
        make_project(self.root, full=[f'{PY} -c "[print(i) for i in range(100)]; raise SystemExit(1)"'])
        self.assertIn("앞부분 60줄 생략", run_check(self.root).stdout)
        make_project(self.root, full=[f'{PY} -c "print(1); raise SystemExit(1)"'])
        self.assertNotIn("생략", run_check(self.root).stdout)

    def test_one_very_long_line_is_not_reported_as_empty(self):
        make_project(self.root, full=[f'{PY} -c "print(\'x\' * 300000); raise SystemExit(1)"'])
        out = run_check(self.root).stdout
        self.assertNotIn("출력 없음", out)
        self.assertIn("xxxx", out)
        self.assertIn("생략", out)

    def test_failed_command_can_be_copied_and_run(self):
        make_project(self.root, full=['{python} -c "raise SystemExit(1)"'])
        line = next(x for x in run_check(self.root).stdout.splitlines() if x.startswith("실패한 명령:"))
        self.assertIn(sys.executable, line)

    def test_config_error_tells_what_to_do(self):
        make_project(self.root)
        (self.root / "harness/check.toml").unlink()
        self.assertIn("사용자에게", run_check(self.root).stdout)

    def test_python_placeholder_uses_running_python(self):
        make_project(self.root, full=['{python} -c "import sys; print(sys.executable); raise SystemExit(1)"'])
        self.assertIn(sys.executable, run_check(self.root).stdout)

    def test_project_venv_is_preferred(self):
        exe = self.root / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
        exe.parent.mkdir(parents=True); exe.write_bytes(b"")
        self.assertEqual(Path(load_check().project_python(str(self.root))), exe)

    def test_elapsed_time_is_shown_per_command(self):
        make_project(self.root, full=[f'{PY} -c "import time; time.sleep(1)"'])
        self.assertRegex(run_check(self.root).stdout, r"[1-9]\.\d초")

    def test_quick_starts_nothing_and_stays_light(self):
        # 새 Python에서 main(["quick"])을 부른 뒤, 띄운 프로그램 수와 불러온 모듈을 본다
        make_project(self.root, quick=["echo ok"])
        code = ("import runpy, subprocess, sys; n = []; real = subprocess.Popen.__init__\n"
                "def spy(self, *a, **k): n.append(1); real(self, *a, **k)\n"
                "subprocess.Popen.__init__ = spy\n"
                "m = runpy.run_path(sys.argv[1]); rc = m['main'](['quick'])\n"
                "print('RESULT', rc, len(n), [x for x in ('dataclasses', 'inspect', 'pathlib', 'urllib') if x in sys.modules])")
        r = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(self.root / "harness/check.py")],
                           capture_output=True, encoding="utf-8")
        self.assertIn("RESULT 0 1 []", r.stdout)      # 1 = 검사 명령 자체

    def test_examples_load(self):
        for name in ("python", "node"):
            cfg = load_check().load_config(KIT / f"examples/check.{name}.toml")
            self.assertTrue(cfg.quick and cfg.full)
            self.assertEqual((cfg.timeout_seconds, cfg.protected), (240, ["harness/"]))
