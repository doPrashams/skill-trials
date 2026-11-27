"""Tool-calling loop. The model only sees the skill name, description, and path."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from collections.abc import Callable

TOOL_OUTPUT_LIMIT = 4000
DEFAULT_MAX_CALLS = 30
DEFAULT_WALL_SECONDS = 300


@dataclass
class AgentResult:
    transcript: list[dict]
    tokens_in: int
    tokens_out: int
    tool_calls: int


@dataclass
class _Pending:
    messages: list[dict] = field(default_factory=list)


def _truncate(text: str) -> str:
    if len(text) <= TOOL_OUTPUT_LIMIT:
        return text
    return text[:TOOL_OUTPUT_LIMIT] + "\n...truncated..."


def _skill_header(skill_dir: str) -> tuple[str, str]:
    text = open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8").read()
    _, front, _body = text.split("---", 2)
    meta: dict[str, str] = {}
    for line in front.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta["name"], meta["description"]


def run_agent(
    job: str,
    skill_dir: str,
    bash: Callable[[str], tuple[int, str]],
    on_approval: Callable[[], None],
    client: object | None = None,
    max_tool_calls: int = DEFAULT_MAX_CALLS,
    wall_seconds: int = DEFAULT_WALL_SECONDS,
    model: str | None = None,
) -> AgentResult:
    name, description = _skill_header(skill_dir)
    body = open(os.path.join(skill_dir, "SKILL.md"), encoding="utf-8").read().split("---", 2)[-1].strip()
    system = (
        f"Skill name: {name}\n"
        f"Skill description: {description}\n"
        "Skill path: /skills/flagsmith-migrate-flags/SKILL.md\n"
        "Follow the skill below exactly. Use only bash, request_approval, and finish.\n\n"
        f"{body}"
    )
    tools = [
        {
            "type": "function",
            "function": {
                "name": "bash",
                "description": "Run a shell command in the migration workspace.",
                "parameters": {
                    "type": "object",
                    "properties": {"command": {"type": "string"}},
                    "required": ["command"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "request_approval",
                "description": "Ask a human to approve the plan. No Flagsmith writes before this returns.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "finish",
                "description": "Stop after the report file has been written.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
    ]
    messages: list[dict] = [
        {"role": "system", "content": system},
        {"role": "user", "content": job},
    ]
    transcript: list[dict] = []
    tokens_in = 0
    tokens_out = 0
    calls = 0
    started = time.monotonic()
    model = model or os.environ.get("AGENT_MODEL", "gpt-4o-mini")
    if client is None:
        from openai import OpenAI

        base = os.environ["LLM_BASE_URL"]
        client = OpenAI(api_key=os.environ["LLM_API_KEY"], base_url=base)

    while calls < max_tool_calls and (time.monotonic() - started) < wall_seconds:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        usage = response.usage
        tokens_in += int(getattr(usage, "prompt_tokens", 0) or 0)
        tokens_out += int(getattr(usage, "completion_tokens", 0) or 0)
        message = response.choices[0].message
        tool_calls = message.tool_calls or []
        messages.append(message.model_dump(exclude_none=True))
        transcript.append({"role": "assistant", "content": message.content, "tool_calls": len(tool_calls)})
        if not tool_calls:
            break
        finished = False
        for call in tool_calls:
            if calls >= max_tool_calls or (time.monotonic() - started) >= wall_seconds:
                break
            calls += 1
            args = json.loads(call.function.arguments or "{}")
            if call.function.name == "bash":
                code, output = bash(str(args.get("command", "")))
                payload = _truncate(f"exit={code}\n{output}")
            elif call.function.name == "request_approval":
                on_approval()
                payload = "approved"
            elif call.function.name == "finish":
                payload = "finished"
                finished = True
            else:
                payload = "unknown tool"
            transcript.append({"role": "tool", "name": call.function.name, "output": payload})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": payload,
                }
            )
        if finished:
            break
    return AgentResult(transcript=transcript, tokens_in=tokens_in, tokens_out=tokens_out, tool_calls=calls)
