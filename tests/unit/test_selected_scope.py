import importlib.util
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "src/parallel-review/skills/review-scope/scripts/review.py"
spec = importlib.util.spec_from_file_location("selected_review", SCRIPT)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def test_overlapping_paths_include_complete_nested_files_once(tmp_path):
    nested = tmp_path / "docs" / "deep"
    nested.mkdir(parents=True)
    doc = nested / "guide.md"
    doc.write_text("first\nlast\n")
    source = tmp_path / "service.py"
    source.write_text("pass")
    (nested / "linked.md").symlink_to(source)
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git/internal.md").touch()

    files = review.selected_files([tmp_path, nested, doc])
    assert files == sorted([doc, source])
    doc_batch, source_batch = review.evidence_batches(files)
    assert "1 | first\n2 | last" in doc_batch["markdown"][0]
    assert "1 | pass" in source_batch["python"][0]


def test_verification_reviews_only_saved_markdown_repairs(tmp_path, monkeypatch, capsys):
    import sys
    edited = tmp_path / "edited.md"
    edited.write_text("# Old section\nUnaffected text.\n## Decision\nChoose a method.\n")
    (tmp_path / "other.md").write_text("Separate document.")
    runs = []
    monkeypatch.setattr(review, "review_batches", lambda batches, scope: runs.append((batches, scope)) or "report")
    monkeypatch.setattr(sys, "argv", ["review.py", "--", str(tmp_path)])
    review.main()
    initial = Path(capsys.readouterr().out.strip())
    assert "No saved Markdown changes" in review.verify_markdown(initial).read_text()
    assert len(runs) == 1
    edited.write_text(edited.read_text().replace("Choose a method.", "Choose one of three methods."))
    review.verify_markdown(initial)
    batches, scope = runs[1]
    batch, = batches
    evidence, = batch["markdown"]
    assert "## Decision" in evidence and "+Choose one of three methods." in evidence
    assert "Unaffected text" not in evidence and "other.md" not in evidence
    assert "persistent obstacle" in scope


def test_manual_review_rejects_free_text_criteria(monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["review.py", "--focus", "invented criteria", "--", "sample.md"])
    with pytest.raises(SystemExit) as rejected:
        review.main()
    assert rejected.value.code == 2


def test_manual_dispatch_pairs_each_markdown_file_with_each_installed_rule(tmp_path, monkeypatch):
    from collections import Counter
    import reviews

    paths = [tmp_path / name for name in ("alpha.md", "beta.md", "gamma.md")]
    for path in paths:
        path.write_text(path.stem.upper())
    calls = []

    def capture(job):
        role, evidence, _ = job
        selected, = [path for path in paths if path.stem.upper() in evidence]
        calls.append((selected, role))
        return role

    monkeypatch.setattr(reviews, "_review", capture)
    reviews.review_batches(review.evidence_batches(paths), "selected files")
    expected = [(path, role) for path in paths for role in reviews.ROLES["markdown"]]
    assert Counter(calls) == Counter(expected)


def test_tree_only_reviews_existing_groups_once_without_opening_files(tmp_path, monkeypatch):
    import json
    import sys
    folder = tmp_path / "collection"
    folder.mkdir()
    (tmp_path / "loose.bin").write_bytes(b"\xff")
    (folder / "grouped.bin").touch()
    jobs = []
    monkeypatch.setattr(review, "review_batches", lambda batches, boundary: jobs.extend(batches) or "report")
    monkeypatch.setattr(sys, "argv", ["review.py", "--tree-only", "--", str(tmp_path), str(folder)])
    review.main()
    batch, = jobs
    root, nested = map(json.loads, batch["tree"])
    assert root["compare_possible_owners"] == {"loose.bin": ["collection/grouped.bin"]}
    assert nested["children"] == ["grouped.bin"]


@pytest.mark.parametrize("filenames", [("guide.MD",), ("service.py",), ("app.ts",),
                                       ("guide.MD", "service.py", "app.ts", "types.pyi")])
@pytest.mark.parametrize("workflow", ["manual", "hook"])
def test_each_reviewer_receives_only_its_file_type(tmp_path, monkeypatch, filenames, workflow):
    import patches
    import reviews

    paths = [tmp_path / name for name in filenames]
    for path in paths:
        path.write_text(path.name)

    jobs = []
    def capture(job):
        role, evidence, _ = job
        jobs.append((role, evidence))
        return role

    monkeypatch.setattr(reviews, "_review", capture)

    if workflow == "manual":
        reviews.review_batches(review.evidence_batches(review.selected_files([tmp_path])), "selected files")
    else:
        sections = "".join(f"*** Add File: {name}\n+{name}\n" for name in filenames)
        groups = patches.review_inputs(dict(tool_name="apply_patch", tool_response="Exit code: 0",
                                            tool_input={"command": "*** Begin Patch\n" + sections + "*** End Patch"}))
        reviews.parallel_review(groups)

    code_roles = {"experience", "function-readability", "entry-point-design",
                  "port-contracts-and-bindings", "package-and-policy-ownership", "error-ownership", "correctness"}
    expected = {"guide.MD": set(reviews.ROLES["markdown"]),
                "app.ts": code_roles,
                "service.py": code_roles | {"module_ordering", "python-api", "python-function-design",
                                            "python-architecture"}}
    expected["types.pyi"] = expected["service.py"]
    for name in filenames:
        assert sorted(role for role, evidence in jobs if name in evidence) == sorted(expected[name])
    if workflow == "manual":
        assert all(sum(name in evidence for name in filenames) == 1 for _, evidence in jobs)
