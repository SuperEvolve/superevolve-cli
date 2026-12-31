"""What a reference solution hands in, read from its script without running it: the files it writes out in full, the
ones beside it that it copies out, and the patches it applies. What it only works with is no answer."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import NamedTuple

NAME = r"""["']?(?P<{0}>[^\s"'<>;|&]+)["']?"""
# `cat > /app/reply.md <<'END' … END`, either way round.
HEREDOC = re.compile(rf"""^cat\s*(?:>\s*{NAME.format("path")}\s*<<-?|<<-?)\s*(?P<quote>["']?)(?P<tag>\w+)(?P=quote)(?:\s*>\s*{NAME.format("path2")})?\s*$\n(?P<text>.*?)^\s*(?P=tag)\s*$""", re.MULTILINE | re.DOTALL)
# `echo '42' > /app/answer.txt`, and printf with or without its '%s'.
LINE = re.compile(rf"""^(?P<how>echo|printf)(?:[ \t]+-[neE]+)?(?:[ \t]+(?P<q>["'])%s(?:\\n)?(?P=q))?[ \t]+(?:'(?P<single>[^']*)'|"(?P<double>[^"]*)"|(?P<bare>[\w.+-]+))[ \t]*>[ \t]*{NAME.format("path")}[ \t]*$""", re.MULTILINE)
BESIDE = r"""["']?(?:/solution|\$\{?\w+\}?)/(?P<file>[^\s"';|&]*)["']?"""
COPY = re.compile(rf"""^\s*cp[ \t]+(?:-\S+[ \t]+)*{BESIDE}[ \t]+{NAME.format("path")}[ \t]*$""", re.MULTILINE)
APPLY = re.compile(r"^.*\b(?:git\s+apply|patch)\b.*$", re.MULTILINE)
KEPT = (".md", ".txt", ".json", ".csv")
MEANT = re.compile(r"answer|gold|expected|reference", re.IGNORECASE)


class Handed(NamedTuple):
    name: str
    text: str | None  # None for a file that is not text, or too long to be one a person reads.
    beside: str | None = None  # Where it lies in the folder of the solution, when it was not written by the script.


def _written(script: str) -> list[tuple[str, str]]:
    found = [(one.start(), one["path"] or one["path2"] or "", one["text"]) for one in HEREDOC.finditer(script)
             if one["quote"] or not re.search(r"\$[\w({]|`", one["text"])]  # What the shell fills in is not known here.
    rest = HEREDOC.sub(lambda one: "\n" * one[0].count("\n"), script)
    for one in LINE.finditer(rest):
        text = one["single"] if one["single"] is not None else one["double"] if one["double"] is not None else one["bare"]
        if one["double"] is not None and re.search(r"[$`\\]", text):
            continue
        if one["how"] == "printf" and not one["q"]:
            if "%" in text.replace("%%", ""):
                continue
            text = text.replace("%%", "%").replace("\\n", "\n")
        found.append((len(script) + one.start(), one["path"], text))
    return [(path, text) for _at, path, text in found if path and not path.startswith(("/dev/", "/logs/verifier/"))]


def handed_in(script: str, asked: str, beside: dict[str, str | None], others: str = "") -> list[Handed]:
    """Of the script, the assignment, the files beside the script by name, and what the other scripts there say."""
    patches = APPLY.findall(script)
    undone = " ".join(line for line in patches if re.search(r"\s(?:-R|--reverse)\b", line))

    def is_answer(path: str) -> bool:
        name = PurePosixPath(path).name
        if name in undone:  # It takes back what made the fault.
            return False
        if re.search(rf"^[^#\n]*(?:>>|\bsed\s+-i|\btee\s+-a)[^\n]*{re.escape(name)}\b", HEREDOC.sub("", script), re.MULTILINE):  # Changed after it was written out.
            return False
        if name in asked:
            return True
        if name.endswith((".patch", ".diff")):
            return True
        return not path.startswith("/tmp/") and not re.search(rf"^\s*(?:\w+=\S+\s+)*(?:python3?|bash|sh|node|uv run)\s+(?:-\S+\s+)*\S*{re.escape(name)}\b", script, re.MULTILINE)

    found = [Handed(PurePosixPath(path).name, text) for path, text in _written(script) if is_answer(path)]
    for one in COPY.finditer(script):
        source = one["file"].strip("/")
        if source in beside:
            to = one["path"]
            found.append(Handed(PurePosixPath(source).name if to.endswith(("/", ".")) else PurePosixPath(to).name, beside[source], source))
        elif source in ("", ".", "*"):
            found += [Handed(PurePosixPath(name).name, text, name) for name, text in beside.items() if not name.endswith((".sh", ".py"))]
    for name, text in beside.items():
        if name.endswith((".patch", ".diff")) and name not in undone and any(PurePosixPath(name).name in line for line in patches):
            found.append(Handed(PurePosixPath(name).name, text, name))
    if not found:
        # Nothing is seen to be handed in. A file no script speaks of is there to be read; one it speaks of is what it works
        # from, unless it is called the answer.
        found = [Handed(name, text, name) for name, text in beside.items() if name.endswith(KEPT) and (PurePosixPath(name).name not in script + others or MEANT.search(PurePosixPath(name).name))]
    return list({one.name: one for one in found}.values())


__all__ = ["Handed", "handed_in"]
