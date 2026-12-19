"""OpenAI 호환 API를 흉내 내는 시험용 서버."""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class serve:
    def __init__(self, tool_style="native", parallel=True, reject_effort=False, cold=0.0, warm=0.0, status=200,
                 location="", slow_effort=0.0, force_tools=True,
                 json_reply='{"color": "red", "count": 3}', reject=()):
        self.tool_style, self.parallel, self.reject_effort = tool_style, parallel, reject_effort
        self.cold, self.warm, self.status, self.location = cold, warm, status, location
        self.slow_effort = slow_effort
        self.force_tools, self.json_reply, self.reject = force_tools, json_reply, tuple(reject)
        self.headers = {}
        self.seen = set()

    def __enter__(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                owner.headers = dict(self.headers)
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                owner.handle(self, body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.handle_error = lambda *args: None  # 시간 초과 시험에서 끊긴 연결은 정상
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()

    def handle(self, handler, body):
        if self.status != 200:
            return self.send(handler, self.status, {"error": f"bad key {self.headers.get('Authorization')}"})
        if self.reject_effort and "reasoning_effort" in body:
            return self.send(handler, 400, {"error": "unknown field reasoning_effort"})
        for field in self.reject:
            if field in body:
                return self.send(handler, 400, {"error": f"unknown field {field}"})
        if "reasoning_effort" in body:
            time.sleep(self.slow_effort)
        prompt = body["messages"][-1]["content"]
        if body.get("stream"):
            time.sleep(self.warm if prompt in self.seen else self.cold)
            self.seen.add(prompt)
            handler.send_response(200)
            handler.send_header("Content-Type", "text/event-stream")
            handler.end_headers()
            for delta in ({"role": "assistant"}, {"content": "ok"}):
                handler.wfile.write(f"data: {json.dumps({'choices': [{'delta': delta}]})}\n\n".encode())
            handler.wfile.write(b"data: [DONE]\n\n")
            return None
        message = {"role": "assistant", "content": "ok"}
        if "response_format" in body and self.json_reply is not None:
            message["content"] = self.json_reply
        if "tool_choice" in body:
            call = {"id": "0", "type": "function", "function": {
                "name": "other_tool" if self.force_tools == "wrong" else "read_file",
                "arguments": json.dumps({"path": "x"})}}
            if self.force_tools == "null":
                message = {"role": "assistant", "content": "ok", "tool_calls": None}
            elif self.force_tools:
                message = {"role": "assistant", "content": None, "tool_calls": [call]}
        elif "tools" in body:
            files = re.findall(r"\w+\.\w+", prompt)[:None if self.parallel else 1]
            calls = [{"id": str(i), "type": "function",
                      "function": {"name": "read_file", "arguments": json.dumps({"path": f})}}
                     for i, f in enumerate(files)]
            if self.tool_style == "native":
                message = {"role": "assistant", "content": None, "tool_calls": calls}
            else:
                message["content"] = f"<tool_call>{json.dumps(calls[0]['function'])}</tool_call>"
        return self.send(handler, 200, {"choices": [{"message": message}], "usage": {"completion_tokens": 7}})

    def send(self, handler, status, data):
        payload = json.dumps(data).encode()
        handler.send_response(status)
        if self.location:
            handler.send_header("Location", self.location)
        handler.send_header("Content-Length", str(len(payload)))
        handler.end_headers()
        handler.wfile.write(payload)
