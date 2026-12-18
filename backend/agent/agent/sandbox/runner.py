"""Run tests in an ephemeral, locked-down Docker container.

- host checkout mounted read-only at /src and copied into a tmpfs, so the
  patch is applied inside the container and the host is never modified
- no network, 1 CPU, 1 GB RAM, PID limit, read-only root fs, no capabilities,
  non-root user, hard timeout (container is killed)
- returns exit code, parsed junit XML and truncated, redacted output
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
import uuid
from pathlib import Path, PurePosixPath

from agent.core.config import get_settings
from agent.core.redact import redact, truncate
from agent.sandbox import images
from agent.sandbox.junit import parse_junit
from agent.sandbox.models import (
    EXIT_PATCH_FAILED, EXIT_SETUP_FAILED, MAX_LOG_CHARS, SandboxJob, SandboxResult,
)

ENTRYPOINT = f"""\
set -u
mkdir -p /work/repo && cd /work/repo
tar -C /src --exclude=./.git -cf - . | tar -xf - || {{ echo "sandbox: copy failed"; exit {EXIT_SETUP_FAILED}; }}
if [ -s /input/patch.diff ]; then
  git apply --whitespace=nowarn /input/patch.diff || {{ echo "sandbox: patch did not apply"; exit {EXIT_PATCH_FAILED}; }}
fi
if [ -d /input/files ]; then cp -R /input/files/. ./ || exit {EXIT_SETUP_FAILED}; fi
exec sh -c "$SANDBOX_CMD"
"""


class SandboxUnavailable(RuntimeError):
    pass


class UnsafePath(ValueError):
    pass


def _docker_client():
    import docker

    if os.getenv("DOCKER_HOST"):
        return docker.from_env()
    # Follow the docker CLI's current context (Docker Desktop's socket lives
    # under ~/.docker/run, not /var/run).
    try:
        host = subprocess.run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                              capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        host = ""
    return docker.DockerClient(base_url=host) if host else docker.from_env()


def _safe_relpath(path: str) -> PurePosixPath:
    rel = PurePosixPath(path)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise UnsafePath(f"refusing to write outside the repo: {path!r}")
    return rel


class DockerSandbox:
    def __init__(self, *, cpus: float = 1.0, memory: str = "1g", pids: int = 256,
                 scratch_dir: Path | None = None) -> None:
        try:
            self.client = _docker_client()
            self.client.ping()
        except Exception as exc:  # noqa: BLE001
            raise SandboxUnavailable(f"Docker is not reachable: {exc}") from exc
        self.cpus, self.memory, self.pids = cpus, memory, pids
        self.scratch_dir = scratch_dir or get_settings().workdir / "sandbox"

    # ------------------------------------------------------------------ images

    def ensure_image(self, project: str, repo: Path, language: str = "python") -> str:
        import docker.errors

        tag = images.image_tag(project, repo, language)
        try:
            self.client.images.get(tag)
        except docker.errors.ImageNotFound:
            self.client.images.build(fileobj=images.build_context(repo), custom_context=True,
                                     tag=tag, rm=True, forcerm=True, pull=False)
        return tag

    # --------------------------------------------------------------------- run

    def run(self, job: SandboxJob, image: str) -> SandboxResult:
        import docker.errors
        import requests.exceptions

        scratch = self.scratch_dir / uuid.uuid4().hex
        input_dir, output_dir = scratch / "input", scratch / "output"
        input_dir.mkdir(parents=True)
        output_dir.mkdir()
        os.chmod(output_dir, 0o777)  # container runs as uid 1000
        try:
            (input_dir / "patch.diff").write_text(job.patch)
            for rel, content in job.files.items():
                target = input_dir / "files" / _safe_relpath(rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content)

            selectors = " ".join(shlex.quote(s) for s in job.test_selector)
            command = f"{job.command} {selectors} --junitxml=/output/junit.xml -p no:cacheprovider".strip()
            container = self.client.containers.create(
                image,
                command=["sh", "-c", ENTRYPOINT],
                environment={"SANDBOX_CMD": command, "HOME": "/tmp", "PYTHONDONTWRITEBYTECODE": "1"},
                volumes={
                    str(job.repo_path.resolve()): {"bind": "/src", "mode": "ro"},
                    str(input_dir.resolve()): {"bind": "/input", "mode": "ro"},
                    str(output_dir.resolve()): {"bind": "/output", "mode": "rw"},
                },
                network_mode="none",
                nano_cpus=int(self.cpus * 1e9),
                mem_limit=self.memory,
                memswap_limit=self.memory,
                pids_limit=self.pids,
                read_only=True,
                tmpfs={"/work": "size=512m,mode=1777", "/tmp": "size=128m,mode=1777"},
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                user="1000:1000",
                labels={"sentry-to-pr": "sandbox"},
            )
            started = time.monotonic()
            timed_out = False
            try:
                container.start()
                exit_code = int(container.wait(timeout=job.timeout_s)["StatusCode"])
            except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError):
                timed_out, exit_code = True, -1
                try:
                    container.kill()
                except docker.errors.APIError:
                    pass
            duration = time.monotonic() - started
            logs = container.logs(stdout=True, stderr=True).decode(errors="replace")
            container.remove(force=True)

            junit = output_dir / "junit.xml"
            report = parse_junit(junit.read_text()) if junit.is_file() and junit.stat().st_size else None
            return SandboxResult(exit_code=exit_code, timed_out=timed_out, duration_s=round(duration, 2),
                                 output=truncate(redact(logs), MAX_LOG_CHARS), report=report, image=image)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
