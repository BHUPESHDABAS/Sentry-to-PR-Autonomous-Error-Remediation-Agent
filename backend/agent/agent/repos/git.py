"""Thin git wrapper. Credentials go in per-command config, never .git/config."""
from __future__ import annotations

import base64
import subprocess
from pathlib import Path


class GitError(RuntimeError):
    pass


def _auth_args(url: str, token: str | None) -> list[str]:
    if not token or not url.startswith("https://github.com/"):
        return []
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return ["-c", "credential.helper=", "-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {basic}"]


def git(*args: str, cwd: Path | None = None, url: str = "", token: str | None = None,
        check: bool = True) -> str:
    cmd = ["git", *_auth_args(url, token), *args]
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                            env={"GIT_TERMINAL_PROMPT": "0", "PATH": _path()})
    if check and result.returncode != 0:
        message = (result.stderr or result.stdout).strip()
        if token:
            message = message.replace(token, "***")
        raise GitError(f"git {args[0]} failed: {message}")
    return result.stdout.strip()


def _path() -> str:
    import os

    return os.environ.get("PATH", "/usr/bin:/bin")
