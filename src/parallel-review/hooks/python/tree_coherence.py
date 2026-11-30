"""Collect sibling names for scoped tree reviews without reading file contents."""
import json
import os
from pathlib import Path
import subprocess


def inventory(root: Path) -> set[str]:
    if not root.is_dir() or root == Path.home() or root in Path.home().parents:
        return set()
    listing = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True)
    if listing.returncode == 0:
        entries = set()
        for raw in listing.stdout.split(b"\0"):
            if not raw:
                continue
            path = root / os.fsdecode(raw)
            if not os.path.lexists(path):
                continue
            entries.add(str(path) + ("/" if path.is_dir() and not path.is_symlink() else ""))
            while path.parent != root:
                path = path.parent
                entries.add(str(path) + "/")
        return entries
    entries = set()
    for directory, folders, files in os.walk(root):
        folders[:] = [name for name in folders if name != ".git"]
        for name in folders + files:
            path = Path(directory) / name
            entries.add(str(path) + ("/" if name in folders and not path.is_symlink() else ""))
    return entries


def sibling_groups(entries: set[str]) -> dict[str, set[str]]:
    groups = {}
    for entry in entries:
        path = Path(entry)
        groups.setdefault(str(path.parent), set()).add(path.name + ("/" if entry.endswith("/") else ""))
    return groups


def changed_groups(before: set[str], after: set[str]) -> list[str]:
    old, new = sibling_groups(before), sibling_groups(after)
    evidence = []
    for parent in sorted(old.keys() | new.keys()):
        previous, current = old.get(parent, set()), new.get(parent, set())
        if previous != current:
            neighbors = {child: sorted(new.get(str(Path(parent) / child), ())) for child in current
                         if child.endswith("/")}
            counterparts = {}
            location = Path(parent)
            for ancestor in (location, *location.parents):
                for sibling in new.get(str(ancestor.parent), ()):
                    if not sibling.endswith("/") or sibling == ancestor.name + "/":
                        continue
                    peer = ancestor.parent / sibling / location.relative_to(ancestor)
                    if str(peer) in new:
                        counterparts[str(peer)] = sorted(new[str(peer)])
            evidence.append(json.dumps(dict(parent=parent, before=sorted(previous), after=sorted(current),
                                            directory_children=neighbors, comparable_directories=counterparts)))
    return evidence


def selected_groups(paths: list[Path]) -> list[str]:
    groups = {}
    for path in paths:
        if path.is_symlink() or not path.exists():
            raise ValueError(f"Expected an existing file or directory: {path}")
        if path.is_dir():
            groups.update(sibling_groups(inventory(path.resolve())))
    evidence = []
    for parent, children in sorted(groups.items()):
        record = dict(parent=parent, children=sorted(children))
        shared = {}
        for folder in sorted(child for child in children if child.endswith("/")):
            for member in groups.get(str(Path(parent) / folder), ()):
                shared.setdefault(member, []).append(folder)
        markers = {member: shared[member] for member in sorted(shared) if len(shared[member]) > 1}
        if markers:
            record["shared_layout_markers"] = markers
        comparisons = {}
        for child in children:
            extension = Path(child).suffix
            if child.endswith("/") or not extension:
                continue
            peers = [folder + nested for folder in children if folder.endswith("/")
                     for nested in groups.get(str(Path(parent) / folder), ())
                     if not nested.endswith("/") and Path(nested).suffix == extension]
            if peers:
                comparisons[child] = sorted(peers)
        if comparisons:
            record["compare_possible_owners"] = comparisons
        evidence.append(json.dumps(record))
    return evidence
