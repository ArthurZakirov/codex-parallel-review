"""Collect explicit full-file evidence and run the plugin's shared review roles."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import mkdtemp

PLUGIN = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PLUGIN / "hooks/python"))
from reviews import review_batches
from file_types import kind
from documents import markdown_edit_evidence
from tree_coherence import selected_groups

BATCH_CHARS = 48_000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="*")
    parser.add_argument("--verify-markdown", type=Path, metavar="REPORT",
                        help="Review saved Markdown repairs against the initial review snapshot.")
    parser.add_argument("--tree-only", action="store_true", help="Review sibling names throughout selected directories.")
    args = parser.parse_args()
    if args.verify_markdown:
        if args.paths or args.tree_only:
            parser.error("--verify-markdown uses the selection recorded with REPORT.")
        print(verify_markdown(args.verify_markdown))
        return
    if not args.paths:
        parser.error("Select at least one path.")

    tree = selected_groups(args.paths)
    files = [] if args.tree_only else selected_files(args.paths)
    if not files and not tree:
        parser.error("No reviewable files or directory entries in the selection.")

    boundary = (PLUGIN / "prompts/shared/selected-scope.md").read_text().strip()
    originals = {}
    batches = evidence_batches(files, originals)
    if tree:
        chunk = []
        size = 0
        for group in tree:
            if chunk and size + len(group) > BATCH_CHARS:
                batches.append({"tree": chunk})
                chunk, size = [], 0
            chunk.append(group)
            size += len(group)
        batches.append({"tree": chunk})
    report = review_batches(batches, boundary)
    inventory = ""
    if files:
        inventory = "\n## Reviewed files\n\n" + "\n".join(f"- `{file}`" for file in files)
    if tree:
        inventory += "\n\n## Directory selections\n\n" + "\n".join(
            f"- `{path.resolve()}`" for path in args.paths if path.is_dir())

    destination = Path(mkdtemp(prefix="parallel-review-")) / "review.md"
    if originals:
        destination.with_name("markdown-originals.json").write_text(json.dumps(originals))
    destination.write_text(report + inventory + "\n")
    print(destination)


def selected_files(paths: list[Path]) -> list[Path]:
    files = set()

    for path in paths:
        if path.is_symlink() or not path.exists():
            raise ValueError(f"Expected an existing file or directory: {path}")
        if path.is_file():
            if not kind(path):
                raise ValueError(f"No reviewer for {path}")
            files.add(path.resolve())
            continue
        for directory, folders, names in os.walk(path, onerror=_raise_error):
            folders[:] = [name for name in folders if name != ".git"]
            for name in names:
                entry = Path(directory) / name
                if kind(entry) and not entry.is_symlink() and entry.is_file():
                    files.add(entry.resolve())
    return sorted(files)


def _raise_error(error: OSError) -> None:
    raise error


def verify_markdown(report: Path) -> Path:
    if not report.is_file() or report.name != "review.md":
        raise ValueError(f"Expected the initial review.md: {report}")
    originals = json.loads(report.with_name("markdown-originals.json").read_text())
    batches = []
    for filename, original in originals.items():
        path = Path(filename)
        if path.is_symlink():
            raise ValueError(f"Selected Markdown file became a symbolic link: {path}")
        saved = path.read_text(encoding="utf-8") if path.exists() else ""
        if original != saved:
            batches.append({"markdown": [markdown_edit_evidence(filename, original, saved)]})
    boundary = (PLUGIN / "prompts/shared/markdown-repair-scope.md").read_text().strip()
    result = review_batches(batches, boundary) if batches else "No saved Markdown changes to review."
    destination = Path(mkdtemp(prefix="parallel-review-verification-")) / "review.md"
    destination.write_text(result + "\n")
    return destination


def evidence_batches(files: list[Path], originals: dict[str, str] | None = None) -> list[dict[str, list[str]]]:
    batches = []
    for path in files:
        source = path.read_text(encoding="utf-8")
        if originals is not None and kind(path) == "markdown":
            originals[str(path)] = source
        numbered = "\n".join(f"{number} | {line}" for number, line in enumerate(source.splitlines(), 1))
        content = f"Full file {path} (line number | literal source):\n{numbered}"
        batches.append({kind(path): [content]})
    return batches


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
