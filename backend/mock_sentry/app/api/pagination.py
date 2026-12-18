"""Sentry-style cursor pagination (``Link`` header with rel=next/previous)."""
from __future__ import annotations

from fastapi import Request, Response


def parse_cursor(cursor: str | None) -> int:
    # Sentry cursors look like "<value>:<offset>:<is_prev>"; we only use offset.
    if not cursor:
        return 0
    try:
        return max(0, int(cursor.split(":")[1]))
    except (IndexError, ValueError):
        return 0


def set_link_header(request: Request, response: Response, offset: int, limit: int, has_more: bool) -> None:
    def link(new_offset: int, rel: str, results: bool) -> str:
        cursor = f"0:{new_offset}:{1 if rel == 'previous' else 0}"
        url = str(request.url.include_query_params(cursor=cursor))
        return f'<{url}>; rel="{rel}"; results="{"true" if results else "false"}"; cursor="{cursor}"'

    response.headers["Link"] = ", ".join([
        link(max(0, offset - limit), "previous", offset > 0),
        link(offset + limit, "next", has_more),
    ])
