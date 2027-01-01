"""Coverage of the project's own JavaScript: the files in ``static/js`` and ``static/pwa`` and the scripts inside templates.

While the browser tests run, ``record`` stores for every executed script which characters never ran (Chromium's
block coverage). ``python -m tests.js.coverage`` maps that back to the source files and fails below 100 %.

An inline script is served with its template tags filled in, so its lines are matched to the template lines by
treating every ``{{ ... }}`` / ``{% ... %}`` as a wildcard. Lines that never appear on any page count as not covered.
Code that is deliberately switched off can be excluded with ``// js-coverage: off`` ... ``// js-coverage: on``.
Like every block coverage, an ``if`` without ``else`` counts as covered once its body ran.
"""

import json
import re
import shutil
import sys
import uuid
from functools import cache
from itertools import accumulate
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / ".js-coverage"
STATIC_DIRS = ("js", "pwa")  # static/<dir> with the project's own scripts; file names must be unique
THIRD_PARTY = {"qrcode.min.js"}
SCRIPT_BLOCK = re.compile(r"<script([^>]*)>(.*?)</script>", re.DOTALL)
TEMPLATE_TAG = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")


def uncovered_offsets(functions: list[dict]) -> set[int]:
    """Offsets of a script that never ran. V8 nests its ranges, so inner (shorter) ranges override outer ones."""
    ranges = sorted(
        (item for function in functions for item in function["ranges"]),
        key=lambda item: (item["startOffset"], -item["endOffset"]),
    )
    missed: set[int] = set()
    for item in ranges:
        span = range(item["startOffset"], item["endOffset"])
        if item["count"]:
            missed.difference_update(span)
        else:
            missed.update(span)
    return missed


def record(scripts: list[tuple[str | None, str, list[dict]]], templates: list[str]) -> None:
    """Store ``(static file name or None for inline scripts, source, V8 functions)`` of executed scripts.

    ``templates`` are the templates rendered for the page: identical scripts exist in several templates.
    """
    DATA_DIR.mkdir(exist_ok=True)
    entries = []
    for name, source, functions in scripts:
        missed = uncovered_offsets(functions)
        lines = []
        offset = 0
        for line in source.split("\n"):
            indent = len(line) - len(line.lstrip())
            stripped = line.strip()
            # V8 counts UTF-16 code units: characters outside the basic plane (most emoji) take two.
            offsets = list(accumulate((2 if char > "\uffff" else 1 for char in line), initial=offset))
            columns = [
                index for index, char in enumerate(stripped) if not char.isspace() and offsets[indent + index] in missed
            ]
            lines.append((stripped, columns))
            offset = offsets[-1] + 1
        entries.append({"file": name, "lines": lines, "templates": templates})
    (DATA_DIR / f"{uuid.uuid4().hex}.json").write_text(json.dumps(entries), encoding="utf-8")


def _code_lines(source: str, first_line: int) -> list[tuple[int, str]]:
    """``(line number, stripped text)`` of the lines that contain code (no blank, comment or pure tag lines)."""
    result = []
    in_comment = excluded = False
    for number, line in enumerate(source.split("\n"), first_line):
        stripped = line.strip()
        if stripped.startswith("// js-coverage:"):
            excluded = stripped.split()[2] == "off"
        if excluded:
            continue
        if in_comment or stripped.startswith("/*"):
            in_comment = "*/" not in stripped
            continue
        if not TEMPLATE_TAG.sub("", stripped) or stripped.startswith("//"):
            continue
        result.append((number, stripped))
    return result


def source_blocks() -> dict[str, list[tuple[int, str]]]:
    """``{"file" or "template:line": code lines}`` of every script the project wrote."""
    blocks = {}
    for path in sorted(path for directory in STATIC_DIRS for path in (ROOT / "static" / directory).glob("*.js")):
        if path.name not in THIRD_PARTY:
            blocks[path.name] = _code_lines(path.read_text(encoding="utf-8"), 1)
    for path in sorted(ROOT.glob("**/templates/**/*")):
        if path.suffix == ".js":
            blocks[str(path.relative_to(ROOT))] = _code_lines(path.read_text(encoding="utf-8"), 1)
        elif path.suffix == ".html":
            text = path.read_text(encoding="utf-8")
            for match in SCRIPT_BLOCK.finditer(text):
                if "json" not in match.group(1) and match.group(2).strip():
                    first_line = text.count("\n", 0, match.start(2)) + 1
                    blocks[f"{path.relative_to(ROOT)}:{first_line}"] = _code_lines(match.group(2), first_line)
    return blocks


@cache
def _pattern(template_line: str) -> re.Pattern[str]:
    return re.compile(".*?".join(re.escape(part) for part in TEMPLATE_TAG.split(template_line)))


def _align(rendered: list, block: list[tuple[int, str]]) -> list[tuple[int, list[int]]]:
    """``(template line number, uncovered columns)`` for every rendered line that stems from ``block``."""
    matches = []
    position = 0
    for text, columns in rendered:
        if not text:
            continue
        # Forward first (skipped template branches), then from the start (template loops repeat lines).
        for index in (*range(position, len(block)), *range(position)):
            if _pattern(block[index][1]).fullmatch(text):
                matches.append((block[index][0], columns))
                position = index + 1
                break
    return matches


def _template_block(rendered: list, inline: dict, templates: list[str]) -> str | None:
    """The script block of the page's templates that a rendered inline script stems from."""

    def similarity(name: str) -> tuple[float, float]:
        matched = len(_align(rendered, inline[name]))
        lines = sum(1 for text, _columns in rendered if text)
        return matched / max(lines, 1), matched / max(len(inline[name]), 1)

    candidates = [name for name in inline if name.rsplit(":", 1)[0] in templates]
    return max(candidates, key=similarity, default=None)


def missed_lines() -> dict[str, list[tuple[int, str]]]:
    """``{block: [(line number, text)]}`` of the code lines that no test ran completely."""
    blocks = source_blocks()
    inline = {name: block for name, block in blocks.items() if "/" in name}
    uncovered: dict[tuple[str, int], set[int]] = {}
    seen = set()
    for path in DATA_DIR.glob("*.json"):
        for entry in json.loads(path.read_text(encoding="utf-8")):
            rendered = entry["lines"]
            name = entry["file"]
            if name is None:
                name = _template_block(rendered, inline, entry["templates"])
            if name is None:
                continue
            for number, columns in _align(rendered, blocks[name]):
                key = (name, number)
                uncovered[key] = uncovered[key] & set(columns) if key in seen else set(columns)
                seen.add(key)
    result = {}
    for name, block in blocks.items():
        missed = [(number, text) for number, text in block if (name, number) not in seen or uncovered[name, number]]
        if missed:
            result[name] = missed
    return result


def erase() -> None:
    shutil.rmtree(DATA_DIR, ignore_errors=True)


def main(arguments: list[str]) -> int:
    if arguments == ["erase"]:
        erase()
        return 0
    total = sum(len(block) for block in source_blocks().values())
    missed = missed_lines()
    count = sum(len(lines) for lines in missed.values())
    for name, lines in missed.items():
        print(f"{name.rsplit(':', 1)[0]}: {', '.join(str(number) for number, _text in lines)}")
    print(f"JavaScript lines: {total}, not covered: {count}, coverage: {100 * (total - count) / total:.2f}%")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
