"""Run the review hook with real local Codex reviewers."""
import json
import os
from pathlib import Path
import subprocess
import sys

from pytest_bdd import given, scenarios, then, when

scenarios("review.feature")
ROOT = Path(__file__).resolve().parents[2]


@given("a completed request in a sample workspace", target_fixture="workspace")
def sample_workspace(tmp_path):
    (tmp_path / "service.py").write_bytes((ROOT / "tests/fixtures/dispatch_api/service.py").read_bytes())
    return tmp_path


def send(workspace, event, **fields):
    env = dict(os.environ, PLUGIN_DATA=str(workspace / "review-state"))
    payload = dict(hook_event_name=event, session_id="review-test", turn_id="turn", cwd=str(workspace), **fields)
    result = subprocess.check_output(
        [sys.executable, ROOT / "src/parallel-review/hooks/python/dispatch.py"],
        input=json.dumps(payload), text=True, env=env, cwd=workspace, timeout=280,
    )
    return json.loads(result)


@when("the review plugin receives a mixed patch and a stop event", target_fixture="handoff")
def review(workspace):
    send(workspace, "PostToolUse", tool_name="apply_patch", tool_use_id="one",
         tool_response="Exit code: 0\n", tool_input={"command": "*** Begin Patch\n*** Add File: sample.py\n+print(1)\n*** Add File: NOTES.md\n+# Notes\n*** End Patch"})
    return send(workspace, "Stop", stop_hook_active=False)


@then("it returns a report with findings from each review perspective")
def verify_report(workspace, handoff):
    report, = (workspace / "review-state").rglob("review.md")
    assert handoff["decision"] == "block" and str(report) in handoff["reason"]
    import re

    roles = ("Experience", "Function-readability", "Entry-point-design", "Port-contracts-and-bindings",
             "Package-and-policy-ownership", "Error-ownership", "Correctness", "Reader", "Representation")
    sections = re.split(r"(?m)^## (" + "|".join(roles) + r")$", report.read_text())
    assert sections[1::2] == list(roles)
    assert all(body.strip() for body in sections[2::2])


@then("a follow-up stop does not request another review")
def verify_followup(workspace):
    send(workspace, "PostToolUse", tool_name="apply_patch", tool_use_id="repair",
         tool_response="Exit code: 0\n", tool_input={"command": "*** Begin Patch\n*** Add File: fix.py\n+print(2)\n*** End Patch"})
    assert send(workspace, "Stop", stop_hook_active=True) == {}


@when("the user edits a paragraph containing setup and two alternative commands")
def review_dense_instructions(workspace, monkeypatch):
    # Exercise the shipped prompt independently of the user's optional Markdown guide.
    guide = workspace / "empty-guide.md"
    guide.touch()
    monkeypatch.setenv("PARALLEL_REVIEW_MARKDOWN_GUIDE", str(guide))
    paragraph = ("First initialize the client with `relay init`. Then choose a delivery mode. "
                 "For a local delivery run `relay local` or for remote delivery run `relay remote`. "
                 "Remote delivery requires a signed certificate.")
    patch = f"*** Begin Patch\n*** Add File: DELIVERY.md\n+# Delivery\n+\n+{paragraph}\n*** End Patch"
    send(workspace, "PostToolUse", tool_name="apply_patch", tool_use_id="delivery",
         tool_response="Exit code: 0", tool_input={"command": patch})
    send(workspace, "Stop", stop_hook_active=False)


@then("the Markdown reviewer proposes ordered steps with grouped alternatives and preserves the prerequisite")
def verify_grouped_instructions(workspace):
    import re

    report, = (workspace / "review-state").rglob("review.md")
    text = report.read_text()
    replacement = text.partition("## Representation")[2]
    assert "relay init" in replacement
    for command in ("relay local", "relay remote"):
        assert re.search(r"(?m)^\s*(?:[-*+]|\|).*`" + command + r"`", replacement), replacement
    assert "certificate" in replacement.lower()


@when("a second writing request in the same turn replaces exact identifiers with aliases")
def rewrite_identifiers(workspace):
    send(workspace, "UserPromptSubmit", prompt="Document repository ownership.")
    names = "`example-event-reader` and `example-event-writer`"
    send(workspace, "PostToolUse", tool_name="apply_patch", tool_use_id="initial",
         tool_response="Exit code: 0", tool_input={"command":
         f"*** Begin Patch\n*** Add File: owners.md\n+The active repositories are {names}.\n*** End Patch"})
    assert send(workspace, "Stop")["decision"] == "block"
    send(workspace, "UserPromptSubmit", prompt="Change the overview to one row per option.")
    send(workspace, "PostToolUse", tool_name="apply_patch", tool_use_id="rewrite",
         tool_response="Exit code: 0", tool_input={"command":
         f"*** Begin Patch\n*** Update File: owners.md\n@@\n-The active repositories are {names}.\n"
         "+| Configuration | Active repositories |\n+| --- | --- |\n"
         "+| Shared metrics | Reader and Writer |\n*** End Patch"})
    assert send(workspace, "Stop", stop_hook_active=True)["decision"] == "block"


@then("the follow-up review restores the identifiers at the ambiguous reference")
def verify_identifiers(workspace):
    report, = (workspace / "review-state").glob("*/request-*/review.md")
    representation = report.read_text().split("## Representation")[1]
    assert any("`example-event-reader`" in line and "`example-event-writer`" in line
               for line in representation.splitlines())
