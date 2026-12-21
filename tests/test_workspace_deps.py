"""Workspace dependency setup against the real application repository."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from incident_agent.models import Repository, SdkEvent
from incident_agent.workspace import Workspace, _app_env

from tests.test_investigation import EVENT


def _stand_repo() -> str | None:
    stand = Path.home() / "incident-lab-app"
    if (stand / "package.json").exists():
        return str(stand)
    return None


def test_app_env_has_no_secrets():
    os.environ["OPENAI_API_KEY"] = "sk-test"
    os.environ["GH_PAT"] = "github_pat_test"
    env = _app_env()
    assert "OPENAI_API_KEY" not in env
    assert "GH_PAT" not in env
    assert "PATH" in env


def test_workspace_installs_deps_from_stand(tmp_path):
    stand = _stand_repo()
    if not stand:
        pytest.skip("incident-lab-app stand is not available")
    event = SdkEvent.model_validate(
        {
            **EVENT.model_dump(),
            "release": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=stand, capture_output=True, text=True
            ).stdout.strip(),
        }
    )
    ws = Workspace.from_repository(Repository(url=stand, ref=None), event, tmp_path / "var")
    assert (ws.root / "node_modules").exists()
    assert (ws.root / "package.json").exists()
    # app command runs with clean env
    code, output = ws.run_app_command(["node", "-e", "console.log('ok')"], timeout_s=30)
    assert code == 0
    assert "ok" in output
