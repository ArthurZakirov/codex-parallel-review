"""Report independently formatted code spans joined by commas in edited Markdown."""
from pathlib import Path
import re

FIELD = r"[A-Za-z_]\w*\s+(?:STRING|TEXT|DATE|TIMESTAMP|BOOLEAN|INT|BIGINT|DOUBLE|FLOAT|DECIMAL)\b(?:\(\d+,\s*\d+\))?"
INVENTORY = re.compile(r"`[^\s`][^`]*`(?:\s*,\s*`[^\s`][^`]*`)+")
PLAIN_FIELDS = re.compile(rf"\b{FIELD}(?:\s*,\s*{FIELD})+", re.IGNORECASE)

def inventory_findings(sections: list[str], cwd: Path) -> list[str]:
    candidates: dict[Path, set[str]] = {}
    for section in sections:
        lines = section.splitlines()
        if not lines:
            continue
        header = re.fullmatch(r"(?:New document (.+):|\*\*\* (?:Add|Update) File: (.+)|--- (.+))", lines[0])
        if not header:
            continue
        path = cwd / next(value for value in header.groups() if value)
        added = candidates.setdefault(path, set())
        for line in lines[1:]:
            if line.startswith("Enclosing sections (context only):"):
                break
            if header[1]:
                added.add(line)
            elif line.startswith("+") and not line.startswith("+++"):
                added.add(line[1:])

    findings = []
    for path, added in candidates.items():
        try:
            current = path.read_text().splitlines()
        except (OSError, UnicodeError):
            continue
        fence = ""
        for number, line in enumerate(current, 1):
            marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
            if marker:
                if not fence:
                    fence = marker[1]
                elif marker[1].startswith(fence) and not marker[2].strip():
                    fence = ""
                continue
            if fence or line not in added:
                continue
            if re.match(r"^ {0,3}\d+[.)]\s*(?:<br\s*/?>|$)", line, re.IGNORECASE):
                findings.append(f"{path}:{number} — keep the numbered marker beside its action; nest details as bullets.")
            # Commas inside one literal (a call, key or SQL type) are syntax.
            prose = re.sub(r"`[^`]*`", " ", line)
            # Check clear sentence boundaries. The reviewer handles ambiguous prose
            # and adjacent source lines that the Markdown renderer may join.
            visible = re.sub(r"\]\([^)]+\)", "]", prose)
            boundary = re.search(r"\b([A-Za-z]{3,})[.!?]\s+[A-Z][a-z]", visible)
            if boundary and boundary[1].lower() not in {"etc", "mrs", "prof", "fig", "inc", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}:
                findings.append(f"{path}:{number} — put each sentence on its own rendered line.")
            for match in [*INVENTORY.finditer(line), *PLAIN_FIELDS.finditer(prose)]:
                findings.append(f"{path}:{number} — {match[0]} — put each item on its own rendered line.")
    return findings
