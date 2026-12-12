"""Lightweight stdlib HTTP scaffold demonstrating role-gated endpoints.

Replace the `generate_reply()` stub with your preferred LLM SDK (OpenAI, Anthropic, Gemini, or local CLI).
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from app import config, context
from app.db import SchoolDB


def generate_reply(role: str, user_message: str, snap: dict[str, Any]) -> str:
    """Stub: wire your LLM client here using the role-appropriate prompt and context."""
    prompt_file = "student_system_prompt.md" if role == "student" else "parent_system_prompt.md"
    system_prompt = config.load_prompt(prompt_file)
    ctx_block = context.build_student_context(snap) if role == "student" else context.build_parent_context(snap)
    return (
        f"[LLM Stub | role={role} | system_prompt_chars={len(system_prompt)}]\n\n"
        f"{ctx_block}\n\n"
        f"Received message: {user_message}"
    )


class Handler(BaseHTTPRequestHandler):
    db = SchoolDB()

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            snap = self.db.latest_snapshot()
            self._send(200, {"ok": True, "has_snapshot": snap is not None})
            return
        if self.path == "/api/v1/checkin":
            snap = self.db.latest_snapshot() or {"assignments": [], "courses": {}, "wins": []}
            self._send(200, snap)
            return
        self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}") if length else {}
        if self.path == "/api/v1/ask":
            role = body.get("role", "parent")
            msg = str(body.get("message") or "").strip()
            snap = self.db.latest_snapshot() or {"assignments": [], "courses": {}, "wins": []}
            self._send(200, {"answer": generate_reply(role, msg, snap)})
            return
        if self.path == "/api/paper-overrides":
            self.db.set_paper_override(
                assignment_key=body["assignment_key"],
                course_short=body.get("course_short", ""),
                title=body.get("title", ""),
                confirmed_by=body.get("confirmed_by", "parent"),
                note=body.get("note", ""),
            )
            self._send(200, {"ok": True})
            return
        self._send(404, {"error": "not_found"})


def main() -> None:
    server = HTTPServer((config.HOST, config.PORT), Handler)
    print(f"Homeschool Agent Starter listening on http://{config.HOST}:{config.PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
