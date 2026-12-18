"""Per-repo sandbox images: runtime + the repo's dependencies, pre-installed.

The image is tagged with a hash of the dependency manifest and this
Dockerfile, so it is rebuilt only when dependencies change. Building is the
only step with network access; test runs have none.
"""
from __future__ import annotations

import hashlib
import io
import tarfile
from pathlib import Path

PYTHON_DOCKERFILE = """\
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends git \\
 && rm -rf /var/lib/apt/lists/* \\
 && useradd --create-home --uid 1000 sandbox
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "pytest>=8" -r /tmp/requirements.txt
USER sandbox
WORKDIR /work
"""

IMAGE_REPO = "sentry-to-pr-sandbox"


def dependency_manifest(repo: Path) -> str:
    req = repo / "requirements.txt"
    return req.read_text() if req.is_file() else ""


def image_tag(project: str, repo: Path, language: str = "python") -> str:
    if language != "python":
        raise ValueError(f"no sandbox image for language {language!r}")
    digest = hashlib.sha256((PYTHON_DOCKERFILE + dependency_manifest(repo)).encode()).hexdigest()[:12]
    return f"{IMAGE_REPO}:{project}-{digest}"


def build_context(repo: Path) -> io.BytesIO:
    """In-memory tar with just the Dockerfile and requirements (no source)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for name, content in (("Dockerfile", PYTHON_DOCKERFILE), ("requirements.txt", dependency_manifest(repo))):
            data = content.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    buf.seek(0)
    return buf
