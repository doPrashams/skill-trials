from types import SimpleNamespace

from trials.agent import run_agent


def _response(name: str, arguments: str, prompt: int, completion: int, call_id: str = "c1"):
    message = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id=call_id,
                function=SimpleNamespace(name=name, arguments=arguments),
            )
        ],
        model_dump=lambda exclude_none=True: {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": call_id,
                    "type": "function",
                    "function": {"name": name, "arguments": arguments},
                }
            ],
        },
    )
    return SimpleNamespace(
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion),
        choices=[SimpleNamespace(message=message)],
    )


class _Completions:
    def __init__(self, responses):
        self.responses = list(responses)

    def create(self, **kwargs):
        return self.responses.pop(0)


def _client(responses):
    return SimpleNamespace(chat=SimpleNamespace(completions=_Completions(responses)))


def test_tool_call_cap_and_token_sum(tmp_path) -> None:
    skill = tmp_path / "flagsmith-migrate-flags"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: flagsmith-migrate-flags\ndescription: Migrate flags.\n---\n\nDo the job.\n")
    responses = [_response("bash", '{"command": "true"}', 10, 2, f"c{i}") for i in range(5)]
    seen = []

    def bash(command: str):
        seen.append(command)
        return 0, "ok"

    result = run_agent("job", str(skill), bash, lambda: None, client=_client(responses), max_tool_calls=2, wall_seconds=30)
    assert result.tool_calls == 2
    assert len(seen) == 2
    assert result.tokens_in == 20
    assert result.tokens_out == 4


def test_tool_output_is_truncated(tmp_path) -> None:
    skill = tmp_path / "flagsmith-migrate-flags"
    skill.mkdir()
    (skill / "SKILL.md").write_text("---\nname: flagsmith-migrate-flags\ndescription: Migrate flags.\n---\n\nDo the job.\n")
    done = _response("finish", "{}", 1, 1, "done")
    responses = [_response("bash", '{"command": "cat"}', 1, 1, "big"), done]

    result = run_agent(
        "job",
        str(skill),
        lambda command: (0, "x" * 5000),
        lambda: None,
        client=_client(responses),
        max_tool_calls=5,
    )
    tool_rows = [row for row in result.transcript if row["role"] == "tool" and row["name"] == "bash"]
    assert len(tool_rows[0]["output"]) < 4100
    assert "truncated" in tool_rows[0]["output"]
