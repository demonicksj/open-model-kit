from kitlib.project import MANIFEST, init, template_files, update
from tests.helpers import TempDirTestCase, capture, kit

SKILL = ".agents/skills/plan-work/SKILL.md"


class UpdateTests(TempDirTestCase):
    def setUp(self):
        super().setUp()
        init(self.root, lambda q: True)
        self.files = template_files("py")
        self.files[SKILL] += "새 줄\n"

    def read(self, p): return (self.root / p).read_text(encoding="utf-8")

    def test_untouched_file_is_updated(self):
        self.assertEqual(update(self.root, self.files), 0)
        self.assertTrue(self.read(SKILL).endswith("새 줄\n"))

    def test_user_edit_is_kept_and_diff_shown(self):
        (self.root / SKILL).write_text("내 버전\n", encoding="utf-8")
        out = capture(update, self.root, self.files)
        self.assertEqual(self.read(SKILL), "내 버전\n")
        self.assertIn("-내 버전", out); self.assertIn("+새 줄", out)

    def test_user_edit_stays_detected_on_next_update(self):
        (self.root / SKILL).write_text("내 버전\n", encoding="utf-8")
        update(self.root, self.files); update(self.root, self.files)
        self.assertEqual(self.read(SKILL), "내 버전\n")

    def test_crlf_is_not_a_user_edit(self):
        p = self.root / SKILL
        p.write_bytes(p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        update(self.root, self.files)
        self.assertTrue(self.read(SKILL).endswith("새 줄\n"))

    def test_deleted_file_is_not_restored(self):
        (self.root / SKILL).unlink()
        self.assertIn(SKILL, capture(update, self.root, self.files))
        self.assertFalse((self.root / SKILL).exists())

    def test_new_template_file_is_added(self):
        self.files[".agents/skills/new/SKILL.md"] = "x\n"
        update(self.root, self.files)
        self.assertEqual(self.read(".agents/skills/new/SKILL.md"), "x\n")

    def test_check_toml_is_never_changed(self):
        (self.root / "harness/check.toml").write_text('full = ["x"]\n', encoding="utf-8")
        self.assertNotIn("check.toml", capture(update, self.root, self.files))
        self.assertEqual(self.read("harness/check.toml"), 'full = ["x"]\n')

    def test_without_manifest_fails_with_hint(self):
        (self.root / MANIFEST).unlink()
        self.assertEqual(update(self.root, self.files), 1)

    def test_changed_kit_files_tell_how_to_commit(self):
        self.files["harness/check.py"] += "# 새 버전\n"
        self.assertIn("KIT_ALLOW_PROTECTED=1", capture(update, self.root, self.files))

    def test_command_reports_when_nothing_changed(self):
        r = kit("update", self.root)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("바뀐 것이 없습니다", r.stdout)
