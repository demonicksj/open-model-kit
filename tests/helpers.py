"""시험 도우미."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
TEMPLATE = KIT / "template"
PY = f'"{sys.executable}"'


class TempDirTestCase(unittest.TestCase):
    """self.root에 임시 폴더를 만든다."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        # 시험 대상이 출력하는 문장이 시험 결과에 섞이지 않게 한다
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))


def capture(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        fn(*args)
    return out.getvalue()


def kit(*args, cwd=None):
    return subprocess.run([sys.executable, str(KIT / "kit.py"), *map(str, args)], stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", timeout=120, cwd=cwd)


def load_check():
    spec = importlib.util.spec_from_file_location("kit_check", TEMPLATE / "harness/check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_project(root, *, quick=(), full=(), timeout=240):
    harness = root / "harness"
    harness.mkdir(exist_ok=True)
    shutil.copy(TEMPLATE / "harness/check.py", harness / "check.py")
    (harness / "check.toml").write_text(
        f"quick = {json.dumps(list(quick))}\nfull = {json.dumps(list(full))}\ntimeout_seconds = {timeout}\n",
        encoding="utf-8")


def run_check(root, mode="full", env=None):
    return subprocess.run([sys.executable, str(root / "harness/check.py"), mode],
                          env={**os.environ, **(env or {})}, stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", timeout=120)


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    return subprocess.run(["git", *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, encoding="utf-8", errors="replace", timeout=120)


def git_init(root):
    git(root, "init")
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@example.com")


def make_repo(root):
    git_init(root)
    git(root, "add", "-A")
    git(root, "commit", "-m", "start")
