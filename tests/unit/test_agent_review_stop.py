"""Test self-review hook exit behavior and input and output boundaries."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[2] / "scripts/agent_review_stop.py"


@pytest.mark.parametrize(
    ("event", "active", "blocked"),
    [("Stop", False, True), ("Stop", True, False), ("PostToolUse", False, False)],
)
def test_review_continues_only_on_first_stop(
    tmp_path: Path, event: str, active: bool, blocked: bool
) -> None:
    transcript = tmp_path / "transcript.txt"
    transcript.write_text("not-for-output", encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-B", str(HOOK)],
        input=json.dumps(
            {
                "hook_event_name": event,
                "stop_hook_active": active,
                "transcript_path": str(transcript),
                "last_assistant_message": "not-for-output",
            }
        ),
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    output = json.loads(result.stdout)
    assert (output.get("decision") == "block") is blocked
    if blocked:
        assert "JEPX" in output["reason"]
        assert "情報集合" in output["reason"]
    else:
        assert output == {}
    assert "not-for-output" not in result.stdout + result.stderr
    assert list(tmp_path.iterdir()) == [transcript]
    assert transcript.read_text(encoding="utf-8") == "not-for-output"


@pytest.mark.parametrize(
    "payload",
    ["invalid", "[]", '{"hook_event_name":"Stop","stop_hook_active":"false"}'],
)
def test_malformed_event_does_not_request_continuation(tmp_path: Path, payload: str) -> None:
    result = subprocess.run(
        [sys.executable, "-B", str(HOOK)],
        input=payload,
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert "agent-review-stop:" in result.stderr
