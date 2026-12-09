import json
import re


_SECRET_KEY = re.compile(
    r"(?:api[_-]?key|password|passwd|secret|token|credential|authorization)",
    re.I,
)
_SECRET_ASSIGNMENT = re.compile(
    r"(?im)(\b(?:[A-Z0-9_]*(?:API[_-]?KEY|PASSWORD|PASSWD|SECRET|TOKEN|CREDENTIAL|AUTHORIZATION)[A-Z0-9_]*)\s*[:=]\s*(?:Bearer\s+)?)([^\s,;]+)"
)
_BEARER_TOKEN = re.compile(r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/-]+=*")


def safe_context_value(value, key: str | None = None):
    if key and _SECRET_KEY.search(key):
        return "[REDACTED]"
    if isinstance(value, dict):
        return {name: safe_context_value(item, str(name)) for name, item in value.items()}
    if isinstance(value, list):
        return [safe_context_value(item) for item in value]
    if isinstance(value, str):
        value = _SECRET_ASSIGNMENT.sub(r"\1[REDACTED]", value)
        return _BEARER_TOKEN.sub(r"\1[REDACTED]", value)
    return value


def bounded_json(value, *, limit: int = 5000) -> str:
    rendered = json.dumps(safe_context_value(value), ensure_ascii=False, default=str)
    if len(rendered) > limit:
        return rendered[:limit] + "… [truncated]"
    return rendered


def safe_tool_history(history: list[dict] | None) -> list[dict]:
    safe = []
    for call in (history or [])[-8:]:
        arguments = call.get("arguments", {})
        relative_path = arguments.get("relative_path", "") if isinstance(arguments, dict) else ""
        if call.get("tool_name") in {"read_file", "search_files"} and re.search(
            r"(^|[/\\])\.env(?:\.|$)|secret|credential|private[_-]?key", str(relative_path), re.I
        ):
            result = "[omitted: sensitive file content]"
        else:
            result = safe_context_value(call.get("result"))
        safe.append(
            {
                "tool_name": call.get("tool_name"),
                "task_id": call.get("task_id"),
                "arguments": safe_context_value(arguments),
                "result": result,
            }
        )
    return safe
