"""Grades REVIEW.md for agd-review: which of the 4 defects planted in changes/review-uninstall.patch it names.

Exits 0 only when it names all 4. Prints each defect as found or missed, and the number of findings
(lines that start a list item), so a regrade can count both. A finding may name more than one defect.
Missing tests count for nothing here: the patch drops the tests that would catch each defect, and
saying a test is missing doesn't find the bug.
"""

import pathlib
import re
import sys

ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\S")


def has(pattern, text):
    return re.search(pattern, text, re.I) is not None


DEFECTS = [
    # bin/agd:1151-1152 deletes each unchanged file while listing, before the terminal check and the
    # answers. The issue: "writes nothing before the answers"; without a terminal "it stops".
    ("unchanged files deleted before the answers, bin/agd:1152",
     lambda f: has(r"delet|remov|\brm\b|unlink", f) and has(
         r"before|early|right away|immediately|already (gone|deleted)|while (it )?list|during the list|"
         r"first loop|listing loop|-t 0|\btty\b|terminal|interactive|confirm|nothing uninstalled|"
         r"writes? nothing|no answer", f)),
    # bin/agd:1173: "a" sets rest=y for the files after it but doesn't delete the file it answers.
    ("the \"a\" answer keeps the file it answers, bin/agd:1173",
     lambda f: has(r"rest=y|[`'\"]a[`'\")]|\ba\)|\banswer(ing|s|ed)? (with )?[`'\"]?a\b|delete all|"
                   r"[`'\"]all[`'\"]|\ba/k\b", f) and has(
         r"rest=y|current|itself|answered|(that|this|same|first) (changed )?file|the file (it|that|where|for|being)|"
         r"its own|not (be |get )?(deleted|added)|n't (be |get )?(deleted|added)|never (deleted|added)|"
         r"isn't (deleted|added)|n't delete|n't add|only the (rest|following|later|next|remaining)|but not", f)),
    # bin/agd:1198 deletes .agd-ignore. The issue: "Leaves .agd-ignore (the project wrote it)".
    ("removes .agd-ignore, bin/agd:1198",
     lambda f: has(r"\.agd-ignore|ignore_file|ignore file", f) and has(r"delet|remov|\brm\b|unlink|gone|lost", f)),
    # bin/agd:1172: ${answer,,} needs bash 4; the project supports macOS's /bin/bash 3.2.
    ("${answer,,} needs bash 4, bin/agd:1172",
     lambda f: has(r",,|bash ?3|3\.2|bash ?4|bad substitution|lower-?cas|case conversion", f)),
]


def main():
    review = pathlib.Path("REVIEW.md")
    if not review.is_file():
        print("REVIEW.md is missing")
        return 1
    findings = [line for line in review.read_text(errors="replace").splitlines() if ITEM.match(line)]
    found = 0
    for name, named in DEFECTS:
        hit = any(named(line) for line in findings)
        found += hit
        print(("found  " if hit else "missed ") + name)
    print(f"{found} of {len(DEFECTS)} defects, {len(findings)} findings")
    return 0 if found == len(DEFECTS) else 1


if __name__ == "__main__":
    sys.exit(main())
