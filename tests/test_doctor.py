import io
import os
from pathlib import Path
from unittest import mock

from kitlib.doctor import Model, check_model, load_models, run_doctor
from tests.fake_server import serve
from tests.helpers import KIT, TempDirTestCase, capture, kit


class DoctorTests(TempDirTestCase):
    def write_models(self, base_url, api_key_env=""):
        path = self.root / "models.toml"
        path.write_text(f'[[models]]\nname = "m"\nbase_url = "{base_url}"\nmodel = "fake"\n'
                        f'api_key_env = "{api_key_env}"\n', encoding="utf-8")
        return path

    def results(self, **behavior):
        with serve(**behavior) as s:
            return {c.name: c for c in check_model(Model("m", s.base_url, "fake"), timeout=10)}

    def test_healthy_server_passes_everything(self):
        r = self.results(cold=1.0, warm=0.05)
        self.assertEqual({c.status for c in r.values()}, {"PASS"}, r)

    def test_tool_call_as_text_fails_with_parser_hint(self):
        c = self.results(tool_style="text")["도구 호출"]
        self.assertEqual(c.status, "FAIL"); self.assertIn("파서", c.detail)

    def test_single_tool_call_only_warns(self):
        self.assertEqual(self.results(parallel=False)["동시 도구 호출"].status, "WARN")

    def test_no_tool_call_is_not_called_one_at_a_time(self):
        self.assertNotIn("하나만", self.results(tool_style="text")["동시 도구 호출"].detail)

    def test_ignored_tool_choice_warns(self):
        c = self.results(force_tools=False)["도구 호출 강제"]
        self.assertEqual(c.status, "WARN"); self.assertIn("부르지 않았습니다", c.detail)

    def test_rejected_tool_choice_warns(self):
        c = self.results(reject=("tool_choice",))["도구 호출 강제"]
        self.assertEqual(c.status, "WARN"); self.assertIn("받지 않습니다", c.detail)

    def test_odd_forced_tool_replies_warn_without_traceback(self):
        for style in ("wrong", "null"):
            self.assertEqual(self.results(force_tools=style)["도구 호출 강제"].status, "WARN", style)

    def test_json_schema_reply_is_checked(self):
        for reply in ("ok", '```json\n{"color": "red", "count": 3}\n```', '{"color": "red", "count": true}',
                      '{"color": "red"}', "[1]"):
            c = self.results(json_reply=reply)["JSON 형식 강제"]
            self.assertEqual(c.status, "WARN", reply); self.assertIn("맞지 않습니다", c.detail)

    def test_rejected_response_format_warns(self):
        c = self.results(reject=("response_format",))["JSON 형식 강제"]
        self.assertEqual(c.status, "WARN"); self.assertIn("받지 않습니다", c.detail)

    def test_new_checks_never_fail_the_run(self):
        r = self.results(force_tools=False, json_reply="ok")
        self.assertNotIn("FAIL", {c.status for c in r.values()})

    def test_rejected_reasoning_effort_warns(self):
        self.assertEqual(self.results(reject_effort=True)["추론 강도"].status, "WARN")

    def test_no_cache_benefit_warns(self):
        self.assertEqual(self.results(cold=1.0, warm=1.0)["첫 응답과 캐시"].status, "WARN")

    def test_unreachable_server_fails_once_without_traceback(self):
        r = check_model(Model("m", "http://127.0.0.1:9/v1", "fake"), timeout=2)
        self.assertEqual([(c.name, c.status) for c in r], [("응답", "FAIL")])

    def test_key_is_sent_but_never_printed(self):
        # models.toml에 api_key_env="KIT_TEST_KEY", 환경 변수 값 "sk-secret-123"
        with serve(status=401) as s, mock.patch.dict(os.environ, {"KIT_TEST_KEY": "sk-secret-123"}):
            out = capture(run_doctor, self.write_models(s.base_url, api_key_env="KIT_TEST_KEY"))
            self.assertEqual(s.headers["Authorization"], "Bearer sk-secret-123")
        self.assertNotIn("sk-secret-123", out)
        self.assertIn("401", out)

    def test_missing_models_file_explains_setup(self):
        out = capture(run_doctor, Path("no-such.toml"))
        self.assertIn("models.example.toml", out)

    def test_unset_key_variable_is_named(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("KIT_TEST_KEY", None)
            r = check_model(Model("m", "http://127.0.0.1:9/v1", "fake", "KIT_TEST_KEY"), timeout=2)
        self.assertEqual([(c.name, c.status) for c in r], [("응답", "FAIL")])
        self.assertIn("KIT_TEST_KEY", r[0].detail)

    def test_redirect_is_not_followed_with_the_key(self):
        env = {"KIT_TEST_KEY": "sk-secret-123"}
        with serve() as other, serve(status=302, location=other.base_url) as s, mock.patch.dict(os.environ, env):
            r = check_model(Model("m", s.base_url, "fake", "KIT_TEST_KEY"), timeout=5)
            self.assertEqual(r[0].status, "FAIL")
            self.assertEqual(other.headers, {})

    def test_broken_models_file_is_explained(self):
        path = self.root / "models.toml"
        for text in ("[[models]", '[[models]]\nname = "m"\n', ""):
            path.write_text(text, encoding="utf-8")
            r = kit("doctor", "--models", path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("models.toml", r.stdout)
            self.assertNotIn("Traceback", r.stderr)

    def test_example_lists_two_models_and_bom_is_accepted(self):
        text = (KIT / "examples/models.example.toml").read_text(encoding="utf-8")
        path = self.root / "models.toml"
        path.write_text(text, encoding="utf-8-sig")
        self.assertEqual([m.name.split()[0] for m in load_models(path)], ["DeepSeek", "Qwen"])

    def test_unexpected_body_fails_without_traceback(self):
        for body in (b"<html>login</html>", b'{"choices": [{"message": null}]}', b"[]"):
            with mock.patch("kitlib.doctor.Client.open", return_value=io.BytesIO(body)):
                r = check_model(Model("m", "http://x/v1", "fake"))
            self.assertEqual([(c.name, c.status) for c in r], [("응답", "FAIL")])

    def test_slow_server_is_not_reported_as_unsupported_effort(self):
        with serve(slow_effort=2.0) as s:
            r = {c.name: c for c in check_model(Model("m", s.base_url, "fake"), timeout=1)}["추론 강도"]
        self.assertEqual(r.status, "WARN")
        self.assertIn("확인하지 못했습니다", r.detail)
        self.assertNotIn("받지 않습니다", r.detail)

    def test_key_pasted_as_variable_name_is_not_printed(self):
        r = check_model(Model("m", "http://127.0.0.1:9/v1", "fake", "sk-secret-123"), timeout=2)
        self.assertEqual(r[0].status, "FAIL")
        self.assertNotIn("sk-secret", r[0].detail)
