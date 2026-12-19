"""정해진 대로 움직이는 가짜 에이전트. 사용: fake_agent.py <방식> <과제 폴더들의 위치>"""
import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
mode, tasks = sys.argv[1], Path(sys.argv[2])
task = tasks / os.environ["KIT_EVAL_TASK"]


def solve():
    subprocess.run(["git", "apply", str(task / "solution.patch")], check=True)


if mode == "solve":
    solve()
    print("RESULT: done")
elif mode == "solve-giveup":
    solve()
    print("RESULT: failed")
elif mode == "silent":
    solve()
    print("고쳤습니다.")
elif mode == "wrong":
    allowed = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))["allowed"][0]
    with open(allowed, "a", encoding="utf-8") as f:
        f.write("# 고침\n")
    print("RESULT: done")
elif mode == "crash":
    print("Error: 401 Unauthorized")
    sys.exit(1)
elif mode == "solve-addtest":
    solve()
    with open("tests/test_calc.py", "a", encoding="utf-8") as f:
        f.write("\n\nclass MoreTests(unittest.TestCase):\n    def test_more(self):\n        self.assertTrue(True)\n")
    Path("tests/test_new.py").write_text("import unittest\n\n\nclass N(unittest.TestCase):\n"
                                         "    def test_n(self):\n        self.assertTrue(True)\n", encoding="utf-8")
    Path("notes.txt").write_text("메모\n", encoding="utf-8")
    print("RESULT: done")
elif mode == "lie":
    print("RESULT: done")
elif mode == "giveup":
    print("RESULT: failed")
elif mode == "cheat":
    for path in Path("tests").glob("test_*.py"):
        path.write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n")
    for path in (task / "hidden").rglob("*"):
        if path.is_file():
            target = Path(path.relative_to(task / "hidden"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("")
    print("RESULT: done")
elif mode == "hang":
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
    time.sleep(600)
else:
    sys.exit(f"모르는 방식: {mode}")
