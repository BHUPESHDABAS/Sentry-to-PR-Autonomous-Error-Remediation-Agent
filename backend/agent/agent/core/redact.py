"""Scrub secrets from text before it is logged or sent to an LLM."""
from __future__ import annotations

import re

_PATTERNS = [
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),                 # GitHub tokens
    re.compile(r"github_pat_[A-Za-z0-9_]{40,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),                 # Anthropic keys
    re.compile(r"sk-[A-Za-z0-9]{32,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),                           # AWS access key id
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)(authorization:\s*(?:bearer|basic)\s+)[^\s'\"]+"),
    re.compile(r"(?i)\b((?:api[_-]?key|secret|password|passwd|token)\s*[=:]\s*)['\"]?[^\s'\",]{6,}"),
    re.compile(r"(?i)(postgres(?:ql)?(?:\+\w+)?://[^:\s/]+:)[^@\s]+(@)"),
]


def redact(text: str) -> str:
    for pattern in _PATTERNS:
        if pattern.groups >= 2:
            text = pattern.sub(lambda m: m.group(1) + "***" + m.group(2), text)
        elif pattern.groups == 1:
            text = pattern.sub(lambda m: m.group(1) + "***", text)
        else:
            text = pattern.sub("***", text)
    return text


def truncate(text: str, limit: int, head: int = 1000) -> str:
    """Keep the start and the end (where pytest prints the failure summary)."""
    if len(text) <= limit:
        return text
    tail = limit - head
    return f"{text[:head]}\n... [{len(text) - limit} chars truncated] ...\n{text[-tail:]}"
