"""업무용 템플릿의 설치와 갱신. 종류(code, work)에 따라 템플릿 폴더와 설치 기록 위치가 달라진다."""
import json
import subprocess
import sys
import unittest
from unittest import mock

from kitlib import project
from kitlib.project import KIT_VERSION, init, template_files, update
from tests.helpers import KIT, TempDirTestCase, capture, kit

YES, NO = (lambda q: True), (lambda q: False)
FIXTURE = KIT / "tests/fixtures/work_template"
WORK_MANIFEST = ".agents/.kit-manifest.json"


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


class WorkInstallTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.dict(project.TEMPLATES, {"work": FIXTURE})
        patch.start()
        self.addCleanup(patch.stop)

    def test_work_installs_without_git_harness_or_questions(self):
        asked = []
        self.assertEqual(init(self.root, lambda q: asked.append(q) or True, kind="work"), 0)
        self.assertEqual(asked, [])
        self.assertFalse((self.root / "harness").exists())
        self.assertFalse((self.root / ".git").exists())
        data = json.loads((self.root / WORK_MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual((data["kind"], data["version"]), ("work", KIT_VERSION))
        self.assertIn("AGENTS.md", data["files"])
        text = (self.root / "AGENTS.md").read_text(encoding="utf-8")
        self.assertNotIn("{{", text)
        self.assertIn(f'{data["python"]} tools/t.py', text)

    def test_existing_file_is_kept_and_the_rest_installs(self):
        (self.root / "AGENTS.md").write_text("mine", encoding="utf-8")
        out = capture(init, self.root, NO, "work")
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), "mine")
        self.assertIn("그대로 둠  AGENTS.md", out)
        self.assertTrue((self.root / "examples/a.md").exists())

    def test_running_again_follows_the_installed_kind_and_changes_nothing(self):
        init(self.root, NO, "work")
        before = snapshot(self.root)
        self.assertEqual(init(self.root, NO), 0)           # --kind 없이
        self.assertEqual(snapshot(self.root), before)

    def test_mixing_kinds_is_refused_and_writes_nothing(self):
        init(self.root, NO, "work")
        before = snapshot(self.root)
        out = capture(init, self.root, YES, "code")
        self.assertIn("한 종류만", out)
        self.assertEqual(snapshot(self.root), before)
        other = self.root / "other"
        other.mkdir()
        init(other, NO)                                    # 코딩용
        before = snapshot(other)
        self.assertEqual(init(other, NO, "work"), 1)
        self.assertEqual(snapshot(other), before)

    def test_both_manifests_are_reported(self):
        init(self.root, NO, "work")
        (self.root / "harness").mkdir()
        (self.root / "harness/.kit-manifest.json").write_text('{"version":"0","python":"py","files":{}}')
        before = snapshot(self.root)
        for command in (("update", self.root), ("init", self.root, "--kind", "work")):
            r = kit(*command)
            self.assertEqual(r.returncode, 1, command)
            self.assertIn("harness/.kit-manifest.json", r.stdout)
            self.assertIn(WORK_MANIFEST, r.stdout)
            self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertEqual(snapshot(self.root), before)

    def test_broken_work_manifest_is_explained(self):
        init(self.root, NO, "work")
        (self.root / WORK_MANIFEST).write_text("<<<<<<< HEAD", encoding="utf-8")
        r = kit("update", self.root)
        self.assertEqual(r.returncode, 1)
        self.assertIn(WORK_MANIFEST, r.stdout)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_update_follows_the_kind_and_leaves_examples_alone(self):
        init(self.root, NO, "work")
        (self.root / "examples/a.md").write_text("우리 팀 예시", encoding="utf-8")
        files = template_files("py", root=FIXTURE)
        files["AGENTS.md"] += "new line\n"
        files["examples/a.md"] = "v2"
        files["examples/b.md"] = "new"
        out = capture(update, self.root, files)
        self.assertIn("갱신함     AGENTS.md", out)
        self.assertNotIn("examples/", out)
        self.assertEqual((self.root / "examples/a.md").read_text(encoding="utf-8"), "우리 팀 예시")
        self.assertFalse((self.root / "examples/b.md").exists())
        self.assertFalse((self.root / "harness").exists())
        self.assertNotIn("KIT_ALLOW_PROTECTED", out)
        data = json.loads((self.root / WORK_MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(data["kind"], "work")

    def test_update_says_so_when_only_the_version_moved(self):
        capture(init, self.root, NO, "work")
        record = self.root / WORK_MANIFEST
        data = json.loads(record.read_text(encoding="utf-8"))
        data["version"] = "0.0.1"
        record.write_text(json.dumps(data), encoding="utf-8")
        out = capture(update, self.root)
        self.assertIn(project.KIT_VERSION, out)
        self.assertIn("바뀐 것이 없습니다", capture(update, self.root))

    def test_update_keeps_a_file_the_user_edited(self):
        init(self.root, NO, "work")
        (self.root / "AGENTS.md").write_text("내 규칙\n", encoding="utf-8")
        files = template_files("py", root=FIXTURE)
        files["AGENTS.md"] += "new line\n"
        out = capture(update, self.root, files)
        self.assertIn("그대로 둠  AGENTS.md", out)
        self.assertEqual((self.root / "AGENTS.md").read_text(encoding="utf-8"), "내 규칙\n")

    def test_code_manifest_keeps_its_shape(self):
        init(self.root, NO)
        data = json.loads((self.root / project.MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual(sorted(data), ["files", "python", "version"])
        self.assertEqual(project.MANIFEST, "harness/.kit-manifest.json")


class WorkCommandTests(TempDirTestCase):
    @unittest.skipUnless((KIT / "template-work/AGENTS.md").exists(), "실제 템플릿은 뒤 과제에서 만든다")
    def test_command_line_takes_kind_and_closed_input(self):
        r = kit("init", self.root, "--kind", "work")       # helpers.kit은 입력을 닫고 실행한다
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.root / WORK_MANIFEST).exists())

    def test_unknown_kind_is_a_usage_error(self):
        self.assertEqual(kit("init", self.root, "--kind", "sales").returncode, 2)
        self.assertEqual(list(self.root.iterdir()), [])


SKILLS = ("write-report-lines", "competitor-brief", "define-feature", "write-user-stories",
          "build-html-page", "review-draft")
EXPECTED = sorted(["AGENTS.md", "tools/check_html.py", "sources/README.md", "outputs/README.md",
                   *(f".agents/skills/{s}/SKILL.md" for s in SKILLS),
                   *(f"examples/{n}" for n in ("README.md", "report-lines.md", "competitor-brief.md",
                                               "feature-definition.md", "user-stories.md", "page.html"))])


class RealWorkTemplateTests(TempDirTestCase):
    """실제 template-work/를 명령으로 설치한다."""

    def test_real_template_installs_exactly_the_designed_files(self):
        r = kit("init", self.root, "--kind", "work")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        files = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        self.assertEqual(files, sorted(EXPECTED + [WORK_MANIFEST]))
        for name in EXPECTED:
            self.assertNotIn("{{", (self.root / name).read_text(encoding="utf-8"), name)
        self.assertIn("work-system-prompt.txt", r.stdout)
        self.assertTrue(project.SYSTEM_PROMPT.is_file())
        data = json.loads((self.root / WORK_MANIFEST).read_text(encoding="utf-8"))
        self.assertEqual((data["kind"], data["version"]), ("work", "0.5.0"))
        self.assertIn("바뀐 것이 없습니다", kit("update", self.root).stdout)

    def test_installed_checker_runs_from_the_project(self):
        kit("init", self.root, "--kind", "work")
        r = subprocess.run([sys.executable, "tools/check_html.py", "examples/page.html"], cwd=self.root,
                           stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_code_install_is_unchanged(self):
        kit("init", self.root, "--yes")
        self.assertTrue((self.root / "harness/check.py").exists())
        self.assertFalse((self.root / "tools").exists())
        self.assertFalse((self.root / WORK_MANIFEST).exists())
        data = json.loads((self.root / "harness/.kit-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(data), ["files", "python", "version"])

