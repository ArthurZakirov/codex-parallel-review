from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / "src/parallel-review/hooks/python"


@pytest.fixture
def hook(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(HOOKS))
    monkeypatch.setenv("PLUGIN_DATA", str(tmp_path / "state"))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    import dispatch
    calls = []

    def review(groups, report):
        calls.append(groups)
        return "report"

    monkeypatch.setattr(dispatch, "parallel_review", review)

    def send(kind, turn="first", **fields):
        return dispatch.handle(dict(hook_event_name=kind, session_id="worker", turn_id=turn, **fields))

    return send, calls


def patch(name, text, call, *, success=True):
    return dict(tool_name="apply_patch", tool_use_id=call,
                tool_input={"command": f"*** Begin Patch\n*** Add File: {name}\n+{text}\n*** End Patch"},
                tool_response=f"Exit code: {0 if success else 1}\n")


def test_stop_reports_inline_inventories_even_when_reviewers_find_nothing(hook, tmp_path):
    send, _ = hook
    body = [
        "| Fields |",
        "| --- |",
        "| `item_id STRING`, `created_on DATE` |",
        "| quantity INT, label TEXT |",
        "| The writer saves rows. The reader checks them. |",
        "| The writer saves rows.<br>The reader checks them. |",
        "1.<br>",
        "2. Save the result.",
        "| • `first`<br>• `second` |",
        "| `(first, second)` |",
        "```sql",
        "first TEXT, second TEXT",
        "```",
        "",
        "    1.",
    ]
    (tmp_path / "sample.md").write_text("\n".join(body))
    event = patch("sample.md", "\n+".join(body), "one")
    send("PostToolUse", cwd=str(tmp_path), **event)
    send("Stop", cwd=str(tmp_path))
    report, = (tmp_path / "state").rglob("review.md")
    findings = report.read_text().splitlines()
    assert sum("own rendered line" in line for line in findings) == 3
    assert any("sample.md:5" in line and "each sentence" in line for line in findings)
    assert sum("numbered marker" in line for line in findings) == 1
    assert any("sample.md:3" in line for line in findings)
    assert any("sample.md:4" in line for line in findings)


def test_reviews_only_accepted_edits_once_and_for_their_own_turn(hook):
    send, calls = hook
    send("PostToolUse", **patch("failed.py", "failed", "f", success=False))
    send("PostToolUse", **patch("image.png", "unsupported", "u"))
    assert send("Stop") == {} and not calls

    first = patch("a.py", "print(1)", "a")
    send("PostToolUse", **first)
    send("PostToolUse", **first)
    send("PostToolUse", **patch("b.py", "print(2)", "b"))
    assert send("Stop", turn="other") == {}
    assert send("Stop")["decision"] == "block"
    assert calls == [{"python": ["*** Add File: a.py\n+print(1)", "*** Add File: b.py\n+print(2)"]}]
    assert send("Stop", stop_hook_active=True) == {}

    send("PostToolUse", **patch("NOTES.md", "# Notes", "c"))
    assert send("Stop", stop_hook_active=True) == {}
    assert len(calls) == 1
    send("PostToolUse", turn="next", **patch("new.py", "x=1", "d"))
    assert send("Stop", turn="next")["decision"] == "block"
    assert len(calls) == 2


def test_followup_request_in_same_turn_reviews_rewrite_with_fresh_budget(hook):
    send, calls = hook
    send("UserPromptSubmit", prompt="Describe the owners")
    send("PostToolUse", **patch("owners.md", "First draft", "initial"))
    send("UserPromptSubmit", prompt="Also include the dependencies")
    first = send("Stop")
    send("PostToolUse", **patch("owners.md", "Automatic repair", "repair"))
    assert send("Stop", stop_hook_active=True) == {}
    send("UserPromptSubmit", prompt="Rewrite the ownership table")
    send("PostToolUse", **patch("owners.md", "Rewritten table", "rewrite"))
    second = send("Stop", stop_hook_active=True)
    assert first["decision"] == second["decision"] == "block"
    assert first["reason"] != second["reason"]
    assert len(calls) == 2
    assert calls[1]["markdown"] == ["Writing request (context only): Rewrite the ownership table",
                                    "*** Add File: owners.md\n+Rewritten table"]
    assert send("Stop") == {}


def test_mixed_patch_routes_by_destination_including_move(hook):
    send, calls = hook
    event = patch("unused", "", "mixed")
    event["tool_input"]["command"] = (
        "*** Begin Patch\n*** Update File: old.txt\n*** Move to: Guide.MD\n@@\n-old\n+new\n"
        "*** Delete File: unused.py\n*** End Patch")
    send("PostToolUse", **event)
    send("Stop")
    groups, = calls
    assert groups["python"] == ["*** Delete File: unused.py"]
    assert groups["markdown"] == ["*** Update File: old.txt\n*** Move to: Guide.MD\n@@\n-old\n+new"]


def test_model_inputs_are_limited_to_assigned_edits_and_guidance(tmp_path, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(HOOKS))
    import reviews
    guide = tmp_path / "guide.md"
    guide.write_text("MARKDOWN_GUIDANCE_CANARY")
    monkeypatch.setenv("PARALLEL_REVIEW_MARKDOWN_GUIDE", str(guide))
    prompts = []

    def capture(command, *, input, cwd, **options):
        assert not list(Path(cwd).iterdir())
        assert "--ignore-user-config" in command
        assert 'permissions.review.filesystem={":minimal"="read"}' in command
        for feature in ("hooks", "plugins", "apps", "shell_tool", "unified_exec"):
            assert any(command[i:i + 2] == ["--disable", feature] for i in range(len(command)))
        prompts.append(input)
        return SimpleNamespace(returncode=0, stdout="No findings.")

    monkeypatch.setattr(reviews.subprocess, "run", capture)
    report = reviews.parallel_review({"code": ["PYTHON_CANARY"], "markdown": ["MARKDOWN_CANARY"]})

    boundary = (reviews.PROMPTS / "shared/review-scope.md").read_text().strip()
    assert boundary not in report
    c1 = (reviews.PROMPTS / "parallel-reviewers/representation/use-exact-identifiers-and-concrete-operations.md").read_text()
    assert sum(c1 in prompt for prompt in prompts) == 1
    assert c1.rstrip().endswith("|") and "Apply these **code-explanation rules**" not in c1
    code_guides = [reviews._guidance_for(role) for role in reviews.ROLES["code"]]
    code_prompts = [prompt for prompt in prompts if "PYTHON_CANARY" in prompt]
    assert len(code_prompts) == len(code_guides)
    assert all(sum(guide in prompt for guide in code_guides) == 1 for prompt in code_prompts)
    assert all(sum(guide in prompt for prompt in code_prompts) == 1 for guide in code_guides)
    assert len(prompts) == len(code_prompts) + 2
    for prompt in prompts:
        assert boundary in prompt
        assert ("PYTHON_CANARY" in prompt) != ("MARKDOWN_CANARY" in prompt)
        assert ("MARKDOWN_CANARY" in prompt) == ("MARKDOWN_GUIDANCE_CANARY" in prompt)


def test_stop_preserves_completed_reviews_when_peers_fail_or_stall(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    monkeypatch.syspath_prepend(str(HOOKS))
    import dispatch
    import reviews

    monkeypatch.setenv("PLUGIN_DATA", str(tmp_path))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setattr(reviews, "REVIEW_SECONDS", 2)
    cli = tmp_path / "codex"
    cli.write_text("#!/bin/sh\nread -r header\nread -r role\ncase $role in\n"
                   "*good*) echo 'Example finding';;\n*failed*) exit 7;;\n"
                   "*) exec /bin/sleep 30;;\nesac\n")
    cli.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(reviews, "_guidance_for", lambda role: role)
    monkeypatch.setattr(reviews, "ROLES", {"markdown": ("good", "failed", "slow1", "slow2", "slow3", "slow4", "slow5", "slow6")})
    event = dict(session_id="test", turn_id="test")
    dispatch.handle(dict(event, hook_event_name="PostToolUse", **patch("guide.md", "Example", "one")))
    start = monotonic()
    with ThreadPoolExecutor(max_workers=1) as pool:
        run = pool.submit(dispatch.handle, dict(event, hook_event_name="Stop"))
        report = dispatch._turn_directory(event) / "review.md"
        while monotonic() - start < 1.5:
            if report.exists() and "Example finding" in report.read_text():
                break
            sleep(0.01)
        assert "Example finding" in report.read_text() and not run.done()
        assert str(report) in run.result(timeout=3)["reason"]
    result = report.read_text()
    assert "Example finding" in result and "exited 7" in result
    assert result.count("deadline reached") == 6
    assert "Review pending." not in result
    assert monotonic() - start < 3.5


@pytest.mark.parametrize(("setting", "expected"), [(0, 0), (2, 2), (3, 3), ("unlimited", 5)])
def test_configured_budget_counts_batches_with_new_edits(hook, tmp_path, setting, expected):
    import json

    (tmp_path / "parallel-review.json").write_text(json.dumps({"max_review_passes": setting}))
    send, calls = hook
    for index in range(5):
        send("PostToolUse", **patch("a.py", f"x={index}", str(index)))
        response = send("Stop", stop_hook_active=index > 0)
        assert bool(response) == (index < expected)
        assert send("Stop", stop_hook_active=True) == {}
    assert len(calls) == expected


def test_failed_reviewer_does_not_repeatedly_spend_the_turn_budget(hook, monkeypatch):
    import dispatch

    send, _ = hook
    def unavailable(groups, report):
        raise RuntimeError("reviewer unavailable")

    monkeypatch.setattr(dispatch, "parallel_review", unavailable)
    send("PostToolUse", **patch("sample.py", "x=1", "first"))
    with pytest.raises(RuntimeError, match="reviewer unavailable"):
        send("Stop")
    send("PostToolUse", **patch("sample.py", "x=2", "retry"))
    assert send("Stop") == {}


def test_shell_edit_in_dirty_document_includes_only_changed_section(hook, tmp_path):
    import subprocess

    send, calls = hook
    root = tmp_path / "project"
    root.mkdir()
    (root / "workflow.md").write_text("# Earlier\nUnrelated dirty text.\n## Commands\nShared setup.\n")
    event = dict(cwd=str(root), tool_name="exec_command", tool_use_id="cat")
    send("PreToolUse", **event)
    subprocess.run(["sh", "-c", "cat >> workflow.md <<'EOF'\nRun cmd.\nEOF"], cwd=root, check=True)
    send("PostToolUse", **event)
    send("Stop")
    text, = calls[0]["markdown"]
    assert "## Commands\nShared setup.\nRun cmd." in text
    assert "+Run cmd." in text
    assert "Unrelated dirty text" not in text


def test_markdown_review_includes_unchanged_peers_from_same_parent(hook):
    from documents import _evidence

    before = "# Choices\n## First\nOne.\n## Second\nTwo.\n## Third\nThree.\n# Appendix\n## Other\nUnrelated."
    evidence = _evidence("design.md", before, before.replace("Two.", "**Benefit**\n\nTwo."))
    for peer in ("First", "Third"):
        assert f"Sibling section (comparison context only):\n## {peer}" in evidence
    assert "+**Benefit**" in evidence and "Unrelated." not in evidence


def test_shell_from_home_changes_dirty_markdown_and_new_code_elsewhere(hook, tmp_path, monkeypatch):
    import shlex
    import subprocess

    send, calls = hook
    home = tmp_path / "home"
    target = tmp_path / "other project"
    home.mkdir()
    target.mkdir()
    monkeypatch.setenv("HOME", str(home))
    (target / "workflow.md").write_text("existing dirty line\n")
    cmd = f"cd {shlex.quote(str(target))} && echo next >> workflow.md && echo done > step.py"
    event = dict(cwd=str(home), tool_name="Bash", tool_use_id="outside", tool_input={"command": cmd})
    send("PreToolUse", **event)
    subprocess.run(["sh", "-c", cmd], cwd=home, check=True)
    send("PostToolUse", **event)
    send("Stop")
    groups, = calls
    assert "+next" in groups["markdown"][0]
    assert "+existing dirty line" not in groups["markdown"][0]
    assert "+done" in groups["python"][0]


def test_absolute_shell_destination_without_changing_directory(hook, tmp_path):
    import subprocess

    send, calls = hook
    start = tmp_path / "start"
    start.mkdir()
    path = tmp_path / "outside.md"
    cmd = f"echo evidence > '{path}'"
    event = dict(cwd=str(start), tool_name="Bash", tool_use_id="absolute", tool_input={"command": cmd})
    send("PreToolUse", **event)
    subprocess.run(["sh", "-c", cmd], cwd=start, check=True)
    send("PostToolUse", **event)
    send("Stop")
    assert calls[0]["markdown"] == [f"New document {path}:\nevidence\n"]


def test_native_patch_survives_empty_snapshot(hook, tmp_path):
    send, calls = hook
    event = dict(patch(str(tmp_path.parent / "external.md"), "new text", "patch"), cwd=str(tmp_path))
    send("PreToolUse", **event)
    send("PostToolUse", **event)
    send("Stop")
    assert "+new text" in calls[0]["markdown"][0]


def test_generator_from_subdirectory_commits_a_sibling_file(hook, tmp_path):
    import subprocess

    send, calls = hook
    repo = tmp_path / "checkout"
    scripts = repo / "scripts"
    scripts.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / ".gitignore").write_text("ignored.md\n")
    (repo / "older.md").write_text("Pre-existing user change.\n")
    (scripts / "generate").write_text(
        "echo generated > ../output.md\necho ignored > ../ignored.md\n"
        "git add ../output.md && git -c user.name=test -c user.email=t@example.org commit -qm generate\n"
    )
    event = dict(cwd=str(tmp_path), tool_name="exec_command", tool_use_id="generate",
                 tool_input={"cmd": "sh generate", "workdir": str(scripts)})
    send("PreToolUse", **event)
    subprocess.run(["sh", "generate"], cwd=scripts, check=True)
    send("PostToolUse", **event)
    send("Stop")
    assert calls == [{"markdown": [f"New document {repo}/output.md:\ngenerated\n"]}]
