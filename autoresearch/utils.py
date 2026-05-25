from __future__ import annotations

import json
import re
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Sequence, TypeVar

T = TypeVar("T")


class SchemaError(ValueError):
    pass


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def slugify(text: str, max_len: int = 80) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text[:max_len] or "research"


def strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 2:
            lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            return "\n".join(lines).strip()
    return text


def safe_parse(raw: str, repair_callback: Callable[[], str]) -> Any:
    """Parse JSON with one repair retry if malformed."""
    candidate = strip_code_fences(raw)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        repaired = strip_code_fences(repair_callback())
        try:
            return json.loads(repaired)
        except json.JSONDecodeError as exc:
            raise SchemaError(f"Could not parse JSON after repair attempt: {exc}") from exc


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SchemaError(message)


def validate_keys(obj: Dict[str, Any], required: Sequence[str], context: str) -> None:
    missing = [key for key in required if key not in obj]
    if missing:
        raise SchemaError(f"{context} missing required keys: {missing}")


def validate_string_list(value: Any, context: str) -> List[str]:
    _require(isinstance(value, list), f"{context} must be a list")
    for item in value:
        _require(isinstance(item, str), f"{context} items must be strings")
    return list(value)


def validate_nested_string_list(value: Any, context: str) -> List[List[str]]:
    _require(isinstance(value, list), f"{context} must be a list")
    out: List[List[str]] = []
    for idx, item in enumerate(value):
        _require(isinstance(item, list), f"{context}[{idx}] must be a list")
        out.append(validate_string_list(item, f"{context}[{idx}]") )
    return out


def validate_snippets(value: Any) -> List[Dict[str, Any]]:
    _require(isinstance(value, list), "snippets must be a list")
    out = []
    for idx, item in enumerate(value):
        _require(isinstance(item, dict), f"snippets[{idx}] must be an object")
        validate_keys(item, ["text", "url", "title"], f"snippets[{idx}]")
        _require(isinstance(item["text"], str), f"snippets[{idx}].text must be a string")
        _require(isinstance(item["url"], str), f"snippets[{idx}].url must be a string")
        _require(isinstance(item["title"], str), f"snippets[{idx}].title must be a string")
        out.append(item)
    return out


def validate_facts(value: Any) -> List[Dict[str, Any]]:
    _require(isinstance(value, list), "facts must be a list")
    out = []
    for idx, item in enumerate(value):
        _require(isinstance(item, dict), f"facts[{idx}] must be an object")
        validate_keys(item, ["claim", "source_url", "confidence"], f"facts[{idx}]")
        _require(isinstance(item["claim"], str), f"facts[{idx}].claim must be a string")
        _require(isinstance(item["source_url"], str), f"facts[{idx}].source_url must be a string")
        _require(isinstance(item["confidence"], (int, float)), f"facts[{idx}].confidence must be numeric")
        confidence = float(item["confidence"])
        _require(0.0 <= confidence <= 1.0, f"facts[{idx}].confidence must be between 0 and 1")
        item = dict(item)
        item["confidence"] = confidence
        out.append(item)
    return out


def dedupe_preserve_order(items: Iterable[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            out.append(item.strip())
    return out


def stringify(obj: Any) -> str:
    if is_dataclass(obj):
        obj = asdict(obj)
    return json.dumps(obj, ensure_ascii=False, indent=2)
