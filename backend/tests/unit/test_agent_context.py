from app.agents.context import bounded_json, safe_tool_history


def test_model_context_redacts_secrets_and_bounds_history():
    history = [
        {
            "tool_name": "read_file",
            "arguments": {"relative_path": "settings.py"},
            "result": {"content": "API_KEY=topsecret\nAuthorization: Bearer abc.def"},
        },
        {
            "tool_name": "read_file",
            "arguments": {"relative_path": ".env"},
            "result": {"content": "PASSWORD=do-not-send"},
        },
    ]

    safe = safe_tool_history(history)
    rendered = bounded_json(safe, limit=1000)

    assert "topsecret" not in rendered
    assert "abc.def" not in rendered
    assert "do-not-send" not in rendered
    assert "omitted: sensitive file content" in rendered


def test_model_context_is_bounded():
    rendered = bounded_json({"output": "x" * 1000}, limit=100)

    assert len(rendered) <= 115
    assert "truncated" in rendered
