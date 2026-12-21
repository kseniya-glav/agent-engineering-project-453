"""Repair phase end-to-end with the real Vitest from the stand."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from incident_agent.models import ModelConfig, Repository, SdkEvent, incident_key
from incident_agent.workflow import run_workflow
from tests.test_investigation import EVENT

STAND = Path.home() / "incident-lab-app"

REGRESSION_TEST = """
import { describe, expect, it } from 'vitest';
import { searchUrl } from '../public/api.js';

describe('search regression', () => {
  it('searchUrl must include q parameter', () => {
    const url = searchUrl('Книга');
    expect(new URL(url, 'http://x').searchParams.get('q')).not.toBeNull();
  });
});
"""


def _stand_available() -> bool:
    return (STAND / "package.json").exists()


@pytest.mark.skipif(not _stand_available(), reason="incident-lab-app stand is not available")
def test_repair_phase_writes_test_and_reproduces(tmp_path: Path):
    event = SdkEvent.model_validate(
        {
            **EVENT.model_dump(),
            "release": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=STAND, capture_output=True, text=True
            ).stdout.strip(),
        }
    )
    replies = [
        {"calls": [{"name": "read_file", "arguments": {"path": "src/search.ts"}}]},
        {"calls": [{"name": "read_file", "arguments": {"path": "public/api.js"}}]},
        {
            "calls": [
                {
                    "name": "write_file",
                    "arguments": {
                        "path": "tests/regression-search.test.ts",
                        "content": REGRESSION_TEST,
                    },
                }
            ]
        },
        {
            "report": {
                "incidentKey": incident_key(event),
                "title": "Search regression",
                "facts": [
                    {
                        "claim": "searchUrl lacks q",
                        "refs": ["source:public/api.js:1-3:x", f"event:{event.event_id}"],
                    }
                ],
                "hypotheses": [
                    {"claim": "h", "refs": ["source:public/api.js:1-3:x"], "check": "c"}
                ],
                "questions": [],
                "action": "a",
                "decision": "repair",
            }
        },
    ]
    result = run_workflow(
        repository=Repository(url=str(STAND), ref=None),
        event=event,
        model=ModelConfig(provider="scripted", replies=replies),
        github=None,
        phase="repair",
    )
    assert result["stop"] == "REPAIR_TEST_ONLY", result.get("stop")
    regression = result["regression"]
    assert regression["failedOnBase"] is True
    assert regression["runtimeErrors"] == 0
    # existing tests and protected files untouched: working copy has only the new test
    import subprocess as sp

    copy = Path("var/app-clone")
    st = sp.run(["git", "status", "--porcelain"], cwd=copy, capture_output=True, text=True)
    changed = [line[3:].strip() for line in st.stdout.splitlines() if line.strip()]
    assert changed == ["tests/regression-search.test.ts"], changed
    # candidate restored: src/public identical to HEAD
    diff = sp.run(
        ["git", "diff", "HEAD", "--", "src", "public"],
        cwd=copy,
        capture_output=True,
        text=True,
    )
    assert diff.stdout == ""


@pytest.mark.skipif(not _stand_available(), reason="incident-lab-app stand is not available")
def test_repair_without_new_test_required(tmp_path: Path):
    event = SdkEvent.model_validate(
        {
            **EVENT.model_dump(),
            "release": subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=STAND, capture_output=True, text=True
            ).stdout.strip(),
        }
    )
    replies = [
        {
            "report": {
                "incidentKey": incident_key(event),
                "title": "No test",
                "facts": [{"claim": "c", "refs": [f"event:{event.event_id}"]}],
                "hypotheses": [{"claim": "h", "refs": [f"event:{event.event_id}"], "check": "c"}],
                "questions": [],
                "action": "a",
                "decision": "repair",
            }
        },
    ]
    result = run_workflow(
        repository=Repository(url=str(STAND), ref=None),
        event=event,
        model=ModelConfig(provider="scripted", replies=replies),
        github=None,
        phase="repair",
    )
    assert result["stop"] == "REGRESSION_TEST_REQUIRED"
