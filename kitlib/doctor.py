"""회사 모델 서버가 코딩 에이전트에 맞게 동작하는지 점검한다."""
import json
import os
import re
import ssl
import time
import tomllib
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path

DEFAULT_MODELS = Path.home() / ".open-model-kit/models.toml"
EXAMPLE = Path(__file__).resolve().parent.parent / "examples/models.example.toml"
READ_FILE = {"type": "function", "function": {
    "name": "read_file", "description": "파일 하나의 내용을 읽는다",
    "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}}


@dataclass
class Model:
    name: str
    base_url: str
    model: str
    api_key_env: str = ""


@dataclass
class Check:
    name: str
    status: str  # PASS, WARN, FAIL
    detail: str


class RequestFailed(Exception):
    def __init__(self, message, http_status=None):
        super().__init__(message)
        self.http_status = http_status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """따라가면 키가 다른 서버로 넘어갈 수 있다."""

    def redirect_request(self, *args):
        return None


def load_models(path):
    data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    try:
        models = [Model(**entry) for entry in data["models"]]
    except (KeyError, TypeError):
        models = []
    if not models or not all(isinstance(v, str) for m in models for v in vars(m).values()):
        raise ValueError("[[models]]마다 name, base_url, model이 글자로 있어야 합니다(api_key_env는 선택).")
    return models


class Client:
    def __init__(self, model, timeout):
        self.model = model
        self.timeout = timeout
        self.key = os.environ.get(model.api_key_env, "").strip() if model.api_key_env else ""
        self.opener = urllib.request.build_opener(NoRedirect)

    def open(self, body):
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        data = json.dumps({"model": self.model.model, **body}).encode("utf-8")
        request = urllib.request.Request(self.model.base_url.rstrip("/") + "/chat/completions", data, headers)
        return self.opener.open(request, timeout=self.timeout)

    def explain(self, error):
        """오류를 한국어 한 줄로 바꾼다. 키는 어떤 경우에도 내보내지 않는다."""
        if isinstance(error, urllib.error.HTTPError):
            try:
                text = error.read().decode("utf-8", errors="replace")
            except (OSError, HTTPException):
                text = ""
            if self.key:
                text = text.replace(self.key, "***")  # 자르기 전에 가려야 키의 일부가 남지 않는다
            return f"HTTP {error.code}: {' '.join(text.split())[:200]}"
        reason = error.reason if isinstance(error, urllib.error.URLError) else error
        if isinstance(reason, ssl.SSLError):
            return f"인증서 오류: {reason}. 회사 인증서가 Windows에 설치됐는지, SSL_CERT_FILE 설정이 맞는지 확인하세요."
        if isinstance(reason, TimeoutError):
            return f"{self.timeout:g}초 안에 응답이 없습니다."
        if isinstance(reason, (OSError, HTTPException)):
            return f"연결 실패: {reason}. 주소와, 프록시를 쓰면 NO_PROXY 설정을 확인하세요."
        return "요청을 만들거나 응답을 읽을 수 없습니다. 주소와 키, OpenAI 호환 API인지 확인하세요."

    def chat(self, prompt, **options):
        """(message, usage)를 돌려준다."""
        try:
            with self.open({"messages": [{"role": "user", "content": prompt}], **options}) as response:
                data = json.loads(response.read())
            return dict(data["choices"][0]["message"]), data.get("usage") or {}
        except (OSError, HTTPException, ValueError, KeyError, IndexError, TypeError) as e:
            raise RequestFailed(self.explain(e), getattr(e, "code", None)) from None

    def first_token(self, prompt):
        """(첫 글자까지 걸린 초, 캐시에서 읽은 토큰 수)를 돌려준다."""
        body = {"messages": [{"role": "user", "content": prompt}], "max_tokens": 16,
                "stream": True, "stream_options": {"include_usage": True}}
        first, cached = None, 0
        started = time.perf_counter()
        try:
            with self.open(body) as response:
                for line in response:
                    if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
                        continue
                    chunk = json.loads(line[5:])
                    if first is None and any(answer_text(c.get("delta") or {}) for c in chunk.get("choices") or []):
                        first = time.perf_counter() - started
                    details = (chunk.get("usage") or {}).get("prompt_tokens_details") or {}
                    cached = details.get("cached_tokens") or cached
        except (OSError, HTTPException, ValueError, AttributeError, TypeError) as e:
            raise RequestFailed(self.explain(e)) from None
        if first is None:
            raise RequestFailed("스트리밍 응답에 내용이 없습니다.")
        return first, cached


def answer_text(message):
    return message.get("content") or message.get("reasoning_content") or message.get("reasoning") or ""


def tool_paths(message):
    """read_file을 바르게 부른 호출의 path 목록."""
    paths = []
    for call in message.get("tool_calls") or []:
        try:
            if call["function"]["name"] == "read_file":
                paths.append(json.loads(call["function"]["arguments"])["path"])
        except (KeyError, TypeError, ValueError):
            pass
    return paths


def check_answer(client):
    message, _ = client.chat("한 단어로 답하세요. 하늘은 무슨 색인가요?", max_tokens=512)
    if answer_text(message):
        return "PASS", "정상"
    return "FAIL", "응답이 비어 있습니다."


def check_tool_call(client):
    message, _ = client.chat("read_file 도구로 README.md를 읽으세요.", tools=[READ_FILE], max_tokens=2048)
    if tool_paths(message):
        return "PASS", "정상"
    text = answer_text(message)
    if "<tool_call" in text or "read_file" in text:
        return "FAIL", "도구 호출이 글자로 나왔습니다. 서버의 도구 호출 파서 설정을 확인하세요."
    return "FAIL", "도구를 부르지 않았거나 인자가 잘못됐습니다."


def check_parallel_tools(client):
    message, _ = client.chat("read_file 도구로 README.md와 setup.py를 한 번에 읽으세요. "
                             "두 호출을 같은 응답에 함께 넣으세요.", tools=[READ_FILE], max_tokens=2048)
    count = len(tool_paths(message))
    if count >= 2:
        return "PASS", f"한 번에 {count}개 호출"
    if count == 0:
        return "WARN", "도구를 부르지 못해 확인하지 못했습니다."
    return "WARN", "한 번에 하나만 부릅니다. 파일을 여러 개 읽을 때 느려질 수 있습니다."


def called_names(message):
    """부른 도구의 이름 목록. 응답 모양이 달라도 멈추지 않는다."""
    names = []
    calls = message.get("tool_calls")
    for call in calls if isinstance(calls, list) else []:
        try:
            names.append(call["function"]["name"])
        except (KeyError, TypeError):
            pass
    return names


def unsupported(option, error):
    """요청 옵션을 서버가 받지 않았는지, 다른 이유로 실패했는지 가른다."""
    if error.http_status in (400, 422):
        return "WARN", f"{option}를 받지 않습니다. {error}"
    return "WARN", f"{option}로 요청하다 실패해 확인하지 못했습니다. {error}"


def check_forced_tool(client):
    choices = (("required", "required"),
               ("read_file 지정", {"type": "function", "function": {"name": "read_file"}}))
    for label, choice in choices:
        try:
            message, _ = client.chat("안녕하세요라고만 답하세요.", tools=[READ_FILE], tool_choice=choice,
                                     max_tokens=2048)
        except RequestFailed as e:
            return unsupported(f"tool_choice({label})", e)
        if "read_file" not in called_names(message):
            return "WARN", (f"tool_choice({label})를 보냈지만 도구를 부르지 않았습니다. "
                            "긴 작업에서 글로만 답하고 끝낼 수 있습니다.")
    return "PASS", "정상"


ANSWER_SCHEMA = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": {
    "type": "object", "properties": {"color": {"type": "string"}, "count": {"type": "integer"}},
    "required": ["color", "count"], "additionalProperties": False}}}


def check_json_schema(client):
    try:
        message, _ = client.chat("사과 세 개가 있습니다. 색과 개수를 답하세요.", response_format=ANSWER_SCHEMA,
                                 max_tokens=2048)
    except RequestFailed as e:
        return unsupported("response_format", e)
    try:
        answer = json.loads(message.get("content") or "")
    except (ValueError, TypeError):
        answer = None
    count = answer.get("count") if isinstance(answer, dict) else None
    if (isinstance(answer, dict) and isinstance(answer.get("color"), str)
            and isinstance(count, int) and not isinstance(count, bool)):
        return "PASS", "정상"
    return "WARN", "답이 스키마에 맞지 않습니다. 구조화된 답을 요구하는 기능은 결과를 다시 확인해야 합니다."


def check_effort(client):
    tokens = {}
    for effort in ("low", "high"):
        try:
            _, usage = client.chat("1부터 100까지의 수 가운데 3이나 5로 나누어떨어지는 수의 합을 구하세요.",
                                   reasoning_effort=effort, max_tokens=8192)
        except RequestFailed as e:
            return unsupported(f"reasoning_effort={effort}", e)
        tokens[effort] = usage.get("completion_tokens", "알 수 없음")
    return "PASS", (f"출력 토큰 low {tokens['low']}, high {tokens['high']}. "
                    "값이 실제로 반영되는지는 이 숫자로 판단하세요.")


def check_cache(client):
    # 맨 앞이 매번 달라야 이전 점검의 캐시가 섞이지 않는다. 약 8,000토큰.
    prompt = f"{uuid.uuid4()}\n" + "".join(
        f"Line {i}: the quick brown fox jumps over the lazy dog.\n" for i in range(570)) + "Reply with ok."
    try:
        cold, _ = client.first_token(prompt)
        warm, cached = client.first_token(prompt)
    except RequestFailed as e:
        return "WARN", str(e)
    times = f"첫 글자까지 {cold:.2f}초, 같은 요청을 다시 보내면 {warm:.2f}초"
    if cached > 0:
        return "PASS", f"{times} (캐시 {cached}토큰)"
    if cold < 0.5:
        return "PASS", f"{times}. 너무 빨라 캐시 효과를 판단하지 않음"
    if warm <= cold * 0.7:
        return "PASS", times
    return "WARN", f"{times}. 캐시 효과가 보이지 않습니다. 서버의 프롬프트 캐시 설정을 확인하세요."


CHECKS = [("응답", check_answer), ("도구 호출", check_tool_call), ("동시 도구 호출", check_parallel_tools),
          ("도구 호출 강제", check_forced_tool), ("JSON 형식 강제", check_json_schema),
          ("추론 강도", check_effort), ("첫 응답과 캐시", check_cache)]


def check_model(model, timeout=120):
    client = Client(model, timeout)
    if model.api_key_env and not client.key:
        # 이름 자리에 키를 그대로 적는 실수가 있으므로, 변수 이름처럼 생겼을 때만 보여 준다
        if re.fullmatch(r"[A-Z_][A-Z0-9_]*", model.api_key_env):
            return [Check("응답", "FAIL", f"환경 변수 {model.api_key_env}가 비어 있습니다.")]
        return [Check("응답", "FAIL", "api_key_env에 적은 환경 변수가 비어 있습니다. "
                                      "키 값이 아니라 OPEN_MODEL_API_KEY 같은 변수 이름을 적어야 합니다.")]
    results = []
    for name, check in CHECKS:
        try:
            results.append(Check(name, *check(client)))
        except RequestFailed as e:
            results.append(Check(name, "FAIL", str(e)))
        if results[0].status == "FAIL":
            break
    return results


def run_doctor(path):
    try:
        models = load_models(path)
    except FileNotFoundError:
        print(f"모델 목록이 없습니다: {path}\n{EXAMPLE}을 그 위치에 복사한 뒤 주소와 모델 이름을 채우세요.")
        return 1
    except (OSError, ValueError) as e:
        print(f"{path}을 읽을 수 없습니다: {e}")
        return 1
    failed = False
    for model in models:
        print(f"\n{model.name} ({model.model})")
        for check in check_model(model):
            print(f"  {check.status}  {check.name}: {check.detail}", flush=True)
            failed = failed or check.status == "FAIL"
    return 1 if failed else 0
