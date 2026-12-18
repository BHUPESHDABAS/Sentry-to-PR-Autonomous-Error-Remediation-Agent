"""Client for the Sentry web API; works against sentry.io or the mock.

Only real Sentry fields are required when parsing (``entries`` with an
``exception`` entry, camelCase frames, tags as a list). The mock's flat spec
fields are used only as a fallback.
"""
from __future__ import annotations

import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator

import httpx

from agent.core.config import get_settings

_NEXT_LINK_RE = re.compile(r'<([^>]+)>;\s*rel="next";\s*results="(true|false)"')


class SentryError(RuntimeError):
    pass


@dataclass(frozen=True)
class Frame:
    filename: str
    function: str | None
    lineno: int | None
    module: str | None = None
    abs_path: str | None = None
    context_line: str | None = None
    pre_context: list[str] = field(default_factory=list)
    post_context: list[str] = field(default_factory=list)
    in_app: bool = False
    vars: dict[str, Any] | None = None

    def location(self) -> str:
        return f"{self.filename}:{self.lineno} in {self.function}"


@dataclass(frozen=True)
class ExceptionInfo:
    type: str
    value: str
    frames: list[Frame]  # oldest call first, as Sentry orders them

    def app_frames(self) -> list[Frame]:
        return [f for f in self.frames if f.in_app]


@dataclass(frozen=True)
class SentryIssue:
    id: str
    short_id: str
    title: str
    culprit: str
    project: str
    status: str
    level: str
    count: int
    first_seen: str
    last_seen: str
    permalink: str
    metadata: dict[str, Any]

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class SentryEvent:
    id: str
    issue_id: str
    title: str
    timestamp: str
    tags: dict[str, str]
    exceptions: list[ExceptionInfo]  # chained, oldest first

    @property
    def primary(self) -> ExceptionInfo:
        return self.exceptions[-1]

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------- parsing

def parse_issue(data: dict) -> SentryIssue:
    project = data.get("project") or {}
    return SentryIssue(
        id=str(data["id"]),
        short_id=data.get("shortId", ""),
        title=data.get("title", ""),
        culprit=data.get("culprit", ""),
        project=project.get("slug", "") if isinstance(project, dict) else str(project),
        status=data.get("status", ""),
        level=data.get("level", "error"),
        count=int(data.get("count") or 0),
        first_seen=data.get("firstSeen", ""),
        last_seen=data.get("lastSeen", ""),
        permalink=data.get("permalink", ""),
        metadata=data.get("metadata") or {},
    )


def _parse_frame(raw: dict) -> Frame:
    lineno = raw.get("lineNo", raw.get("lineno"))
    context_line = raw.get("context_line")
    pre = raw.get("pre_context")
    post = raw.get("post_context")
    # Sentry API: context = [[lineno, line], ...]; split it around lineno.
    if context_line is None and raw.get("context") and lineno is not None:
        pre, post = [], []
        for n, line in raw["context"]:
            if n < lineno:
                pre.append(line)
            elif n == lineno:
                context_line = line
            else:
                post.append(line)
    return Frame(
        filename=raw.get("filename") or raw.get("absPath") or "",
        function=raw.get("function"),
        lineno=lineno,
        module=raw.get("module"),
        abs_path=raw.get("absPath", raw.get("abs_path")),
        context_line=context_line,
        pre_context=list(pre or []),
        post_context=list(post or []),
        in_app=bool(raw.get("inApp", raw.get("in_app", False))),
        vars=raw.get("vars"),
    )


def _parse_exception_values(values: list[dict]) -> list[ExceptionInfo]:
    return [
        ExceptionInfo(
            type=v.get("type") or "",
            value=v.get("value") or "",
            frames=[_parse_frame(f) for f in ((v.get("stacktrace") or {}).get("frames") or [])],
        )
        for v in values
    ]


def parse_event(data: dict, issue_id: str | None = None) -> SentryEvent:
    values: list[dict] = []
    for entry in data.get("entries") or []:
        if entry.get("type") == "exception":
            values = entry.get("data", {}).get("values") or []
            break
    if not values:
        values = (data.get("exception") or {}).get("values") or []

    raw_tags = data.get("tags") or []
    tags = ({t["key"]: t["value"] for t in raw_tags} if isinstance(raw_tags, list)
            else {str(k): str(v) for k, v in raw_tags.items()})
    return SentryEvent(
        id=str(data.get("eventID") or data.get("id")),
        issue_id=str(data.get("groupID") or data.get("issue_id") or issue_id or ""),
        title=data.get("title", ""),
        timestamp=data.get("dateCreated") or data.get("timestamp") or "",
        tags=tags,
        exceptions=_parse_exception_values(values),
    )


# ---------------------------------------------------------------------- client

class SentryClient:
    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        org: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        retries: int = 3,
        timeout: float = 15.0,
    ) -> None:
        settings = get_settings()
        self.org = org or settings.sentry_org
        token = settings.sentry_auth_token if token is None else token
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.retries = retries
        self._http = httpx.Client(
            base_url=(base_url or settings.sentry_base_url).rstrip("/"),
            headers=headers, timeout=timeout, transport=transport,
        )

    def __enter__(self) -> "SentryClient":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        delay = 0.5
        for attempt in range(self.retries + 1):
            try:
                resp = self._http.request(method, url, **kwargs)
            except httpx.TransportError as exc:
                if attempt == self.retries:
                    raise SentryError(f"{method} {url}: {exc}") from exc
            else:
                if resp.status_code not in (429, 500, 502, 503, 504) or attempt == self.retries:
                    if resp.is_error:
                        raise SentryError(f"{method} {url}: HTTP {resp.status_code} {resp.text[:200]}")
                    return resp
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    delay = float(retry_after)
            time.sleep(delay)
            delay *= 2
        raise AssertionError("unreachable")

    def _paginate(self, url: str, params: dict | None, limit: int | None) -> Iterator[dict]:
        seen = 0
        next_url: str | None = url
        while next_url:
            resp = self._request("GET", next_url, params=params)
            params = None  # the next link already carries the query
            for item in resp.json():
                yield item
                seen += 1
                if limit is not None and seen >= limit:
                    return
            match = _NEXT_LINK_RE.search(resp.headers.get("Link", ""))
            next_url = match.group(1) if match and match.group(2) == "true" else None

    # ---- API

    def list_issues(
        self,
        project: str,
        *,
        stats_period: str = "24h",
        query: str = "is:unresolved",
        sort: str = "freq",
        limit: int | None = 100,
    ) -> list[SentryIssue]:
        params = {"statsPeriod": stats_period, "query": query, "sort": sort,
                  "limit": min(limit or 100, 100)}
        url = f"/api/0/projects/{self.org}/{project}/issues/"
        return [parse_issue(item) for item in self._paginate(url, params, limit)]

    def get_issue(self, issue_id: str) -> SentryIssue:
        return parse_issue(self._request("GET", f"/api/0/issues/{issue_id}/").json())

    def latest_event(self, issue_id: str) -> SentryEvent:
        data = self._request("GET", f"/api/0/issues/{issue_id}/events/latest/").json()
        return parse_event(data, issue_id)

    def update_status(self, issue_id: str, status: str, details: dict | None = None) -> SentryIssue:
        body = {"status": status, "statusDetails": details or {}}
        return parse_issue(self._request("PUT", f"/api/0/issues/{issue_id}/", json=body).json())
