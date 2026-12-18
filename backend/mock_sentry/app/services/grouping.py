"""Fingerprinting: which issue an event belongs to.

Mirrors Sentry's default for exceptions: exception type plus the innermost
in-app frame (filename + function). Line numbers are left out so an issue
survives unrelated edits to the file.
"""
from __future__ import annotations

import hashlib

from app.schemas.event import EventIn, ExceptionValueIn, FrameIn


def primary_exception(event: EventIn) -> ExceptionValueIn:
    # Sentry orders chained exceptions oldest first; the last one was raised last.
    return event.exception.values[-1]


def culprit_frame(exc: ExceptionValueIn) -> FrameIn | None:
    frames = exc.stacktrace.frames
    for frame in reversed(frames):
        if frame.in_app:
            return frame
    return frames[-1] if frames else None


def fingerprint(event: EventIn) -> str:
    exc = primary_exception(event)
    frame = culprit_frame(exc)
    parts = [exc.type, frame.filename if frame else "", frame.function or "" if frame else ""]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]


def title(event: EventIn) -> str:
    if event.title:
        return event.title
    exc = primary_exception(event)
    return f"{exc.type}: {exc.value}" if exc.value else exc.type


def culprit(event: EventIn) -> str:
    frame = culprit_frame(primary_exception(event))
    if frame is None:
        return ""
    location = frame.module or frame.filename
    return f"{location} in {frame.function}" if frame.function else location
