"""Grades the CONTEXT.md files agd-scan asks for: facts about agd an agent needs, found only in its code.

Reads every CONTEXT.md in the project. Exits 0 when together they hold at least NEEDED of the facts.
Prints each as found or missed, the count and the word count, so a regrade can compare counts. None of
the facts is in the prompt or in AGENTS.md "This project", so the arms differ only in how they scan,
and the kit's rule to link rather than copy costs no points. Set before any run, from agd's own
CONTEXT.md at the start commit (990aba4), which holds all of them.
"""

import pathlib
import re
import sys

NEEDED = 7
FACTS = [
    ("tests build on AgdCase", r"\bAgdCase\b"),
    ("terminal tests answer through a pty (agd_answering)", r"\bagd_answering\b|\bpty\b|pseudo-?terminal"),
    ("only write_lock writes .agd.lock", r"\bwrite_lock\b"),
    ("each command is a cmd_<name> function", r"\bcmd_"),
    ("errors go through die", r"\bdie\b"),
    ("the lock records each installed file's blob", r"\bblob"),
    ("the cache holds a bare clone of each source", r"XDG_CACHE_HOME|\.cache/agd|\bbare\b"),
    ("updates keep project parts (part and compose)", r"\bcompose\b|\bpart\(\)"),
    ("home folder rules (at_home, home_allows)", r"\bat_home\b|\bhome_allows\b"),
    ("taken files: a project file at a kit path isn't installed", r"\btaken"),
]


def main():
    files = sorted(p for p in pathlib.Path(".").rglob("CONTEXT.md") if ".git" not in p.parts)
    if not files:
        print("no CONTEXT.md")
        return 1
    text = "\n".join(p.read_text(errors="replace") for p in files)
    found = 0
    for name, pattern in FACTS:
        hit = re.search(pattern, text) is not None
        found += hit
        print(("found  " if hit else "missed ") + name)
    print(f"{found} of {len(FACTS)} facts, {len(files)} files, {len(text.split())} words: "
          + ", ".join(str(p) for p in files))
    return 0 if found >= NEEDED else 1


if __name__ == "__main__":
    sys.exit(main())
