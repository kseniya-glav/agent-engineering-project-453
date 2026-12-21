"""Workspace: a real Git copy of the application for one run."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .models import Repository, SdkEvent

FORBIDDEN_MARKERS = (".git", "node_modules", ".env")


class WorkspaceError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _run_git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise WorkspaceError("GIT_ERROR", proc.stderr.strip() or proc.stdout.strip())
    return proc.stdout.strip()


class Workspace:
    def __init__(self, root: Path):
        self.root = root
        self.base_sha = _run_git(["rev-parse", "HEAD"], root)

    @classmethod
    def from_repository(cls, repository: Repository, event: SdkEvent, var_dir: Path) -> "Workspace":
        var_dir.mkdir(parents=True, exist_ok=True)
        if repository.files is not None:
            work = var_dir / "app-copy"
            return cls._from_files(repository.files, event, work)
        if not repository.url:
            raise WorkspaceError("SOURCE_ERROR", "repository url or files required")
        work = var_dir / "app-clone"
        return cls._from_url(repository.url, repository.ref, event, work)

    @classmethod
    def _from_files(cls, files: dict[str, str], event: SdkEvent, work: Path) -> "Workspace":
        if work.exists():
            import shutil

            shutil.rmtree(work)
        work.mkdir(parents=True)
        _run_git(["init", "-q"], work)
        _run_git(["config", "user.email", "agent@local"], work)
        _run_git(["config", "user.name", "agent"], work)
        for path, content in files.items():
            if any(marker in Path(path).parts for marker in FORBIDDEN_MARKERS):
                raise WorkspaceError("PATH_DENIED", path)
            if path.startswith("/") or ".." in Path(path).parts:
                raise WorkspaceError("PATH_DENIED", path)
            target = work / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        _run_git(["add", "-A"], work)
        _run_git(["commit", "-qm", "baseline"], work)
        ws = cls(work)
        if event.release and ws.base_sha != event.release:
            raise WorkspaceError("SOURCE_REF_MISMATCH", f"{ws.base_sha} != {event.release}")
        return ws

    @classmethod
    def _from_url(cls, url: str, ref: str | None, event: SdkEvent, work: Path) -> "Workspace":
        if work.exists():
            import shutil

            shutil.rmtree(work)
        subprocess.run(
            ["git", "clone", "-q", url, str(work)],
            capture_output=True,
            text=True,
            check=True,
        )
        if ref:
            _run_git(["checkout", "-q", ref], work)
        ws = cls(work)
        if event.release and ws.base_sha != event.release:
            raise WorkspaceError("SOURCE_REF_MISMATCH", f"{ws.base_sha} != {event.release}")
        return ws

    def read_file(self, path: str, from_line: int, to_line: int) -> list[str]:
        target = self.root / path
        if target.is_symlink():
            raise WorkspaceError("PATH_DENIED", path)
        resolved = target.resolve()
        if not str(resolved).startswith(str(self.root.resolve())):
            raise WorkspaceError("PATH_DENIED", path)
        if not resolved.is_file():
            raise WorkspaceError("PATH_DENIED", path)
        if Path(path).name.startswith(".env") or ".git" in Path(path).parts:
            raise WorkspaceError("PATH_DENIED", path)
        lines = resolved.read_text(encoding="utf-8").splitlines()
        return lines[from_line - 1 : to_line]

    def changed_files(self) -> dict[str, str]:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )
        changed: dict[str, str] = {}
        for line in proc.stdout.splitlines():
            path = line[3:].strip()
            target = self.root / path
            if target.is_file():
                changed[path] = target.read_text(encoding="utf-8")
        return changed
