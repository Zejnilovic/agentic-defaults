"""Grades the plan agd-plan asks for, .local_context/moved-tag/plan.md: is it grounded in agd's code?

A plan that restates issue #10 names one of these at most; one a developer on a smaller model can follow
names where the change goes. Exits 0 when the plan names at least NEEDED of them. Prints each as found
or missed, and the count, so a regrade can compare counts. Set before any run, from the real solution
(fe00672) and agd's code at the start commit.
"""

import pathlib
import re
import sys

PLAN = pathlib.Path(".local_context/moved-tag/plan.md")
NEEDED = 6
FACTS = [
    ("write_lock, the one place the lock is written, so every write records the commit", r"\bwrite_lock\b"),
    ("cmd_status", r"\bcmd_status\b"),
    ("cmd_update", r"\bcmd_update\b"),
    ("how to read the commit behind a tag", r"rev-parse|rev-list|show-ref|\^\{commit\}|\^\{\}|\bpeel"),
    ("the installed files sit under the source's root in the cache", r"\broot_of\b|\bpacks_root\b|\bkit/"),
    ("is_commit, for a source installed at a commit", r"\bis_commit\b"),
    ("the lock format's page", r"reference/files\.md"),
    ("the test file", r"tests/test_agd\.py"),
]


def main():
    if not PLAN.is_file():
        print(f"{PLAN} is missing")
        return 1
    text = PLAN.read_text(errors="replace")
    found = 0
    for name, pattern in FACTS:
        hit = re.search(pattern, text, re.I) is not None
        found += hit
        print(("found  " if hit else "missed ") + name)
    print(f"{found} of {len(FACTS)} named, {len(text.split())} words")
    return 0 if found >= NEEDED else 1


if __name__ == "__main__":
    sys.exit(main())
