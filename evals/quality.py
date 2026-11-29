#!/usr/bin/env python3
"""Grade what an eval run's tests don't check, from its diff. A maintainer tool, not part of the kit.

For each run of the given tasks in <out>/results.tsv, reads <out>/<run>/diff.patch and writes
a row to <out>/quality.tsv, plus a row for each task's real commit (run "real") to compare
with. It calls no model and runs none of the runs' code; it rewrites quality.tsv each time.

Usage:
  python3 evals/quality.py --task SPEC.json [SPEC.json ...] [--out DIR]

A task spec (see evals/run.py) may have a "quality" object:
  real   the commit that solved the task in the project, graded as run "real"
  done   the items the prompt's "Done when" names: {"path"} is met when the change touches
         that path (a pattern as in "allowed"), {"path", "added"} when a line it adds there
         matches the regular expression "added"
  conventions  items in the same form that the project's rules ask for but the prompt doesn't
  shell  path patterns of bash scripts, for bash4, arrays, not_portable and shellcheck_new
  code   path patterns of code, for code_lines (test files don't count)

Columns:
  done, done_items  items met, and items in all; missed names the others (label ~ regex)
  conventions, conventions_items, conventions_missed   the same for conventions
  tests_added       "def test" lines added minus those removed in the spec's test files
  code_lines        lines added plus lines removed in code files
  bash4             added shell lines using a feature that bash 3.2 (macOS /bin/bash) lacks
  arrays            added shell lines using a bash array, other than bash's own (BASH_REMATCH ...)
  not_portable      added shell lines using a tool option that fails on macOS or on Linux
  shellcheck_new    shellcheck warnings and errors the change adds to shell files, by code
                    (- when shellcheck isn't installed)
Comment lines don't count for bash4, arrays and not_portable. The checks match text, so a
string or heredoc can match too: each hit is printed, to check by eye.
"""

import argparse
import collections
import csv
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import run  # noqa: E402  evals/run.py: load_task, matches, git

COLUMNS = ["run", "task", "arm", "setup", "rep", "done", "done_items", "missed", "conventions", "conventions_items",
           "conventions_missed", "tests_added", "code_lines", "bash4", "arrays", "not_portable", "shellcheck_new"]

# Each fails on bash 3.2.57, macOS /bin/bash (checked 2026-11-28).
BASH4 = [
    r"\b(?:declare|local|typeset|readonly)(?:\s+-\w+)*\s+-[a-zA-Z]*[Agn]",  # -A, -g, -n
    r"\b(?:mapfile|readarray|coproc)\b",
    r"\$\{[#!]?\w+(?:\[[^\]]*\])?[\^,]",  # ${x,,} ${x^}
    r"\$\{[#!]?\w+(?:\[[^\]]*\])?@[A-Za-z]\}",  # ${x@Q}
    r"&>>|\|&",
    r";;?&",  # case fall-through
    r"\bshopt\s+-s\s+(?:\w+\s+)*(?:globstar|lastpipe)\b",
    r"\bwait\s+-n\b",
    r"(?:\[\[?|\btest)\s+-v\s",
    r"\$\{\w+\[-\d+\]\}",
    r"\{-?\d+\.\.-?\d+\.\.-?\d+\}",
    r"\$\{?(?:BASHPID|EPOCHSECONDS|EPOCHREALTIME)\b",
    r"\bprintf\b.*%\([^)]*\)T",
]
OWN_ARRAYS = ("BASH_REMATCH|PIPESTATUS|FUNCNAME|BASH_SOURCE|BASH_LINENO|BASH_ARGV|BASH_ARGC|BASH_VERSINFO"
              "|GROUPS|DIRSTACK|COMP_WORDS|COMPREPLY")
ARRAYS = [
    rf"\$\{{[#!]?(?!(?:{OWN_ARRAYS})\[)\w+\[",
    r"\b(?:declare|local|typeset|readonly)(?:\s+-\w+)*\s+-[a-zA-Z]*[aA]\b",
    r"\bread(?:\s+-\w+)*\s+-\w*a\b",
]
# Each fails with macOS's own tools or in Linux (GNU) ones (checked 2026-11-28).
NOT_PORTABLE = [
    r"\bgrep(?:\s+-[a-zA-Z]+)*\s+-[a-zA-Z]*P",  # GNU only
    r"\bsed(?:\s+-[a-zA-Z]+)*\s+-[a-zA-Z]*i(?=\s|$)",  # macOS needs -i<suffix>; -i '' fails on Linux
    r"\bdate(?:\s+-[a-zA-Z]+)*\s+-[a-zA-Z]*[djv]",  # -d GNU only; -j, -v macOS only
    r"\bstat(?:\s+-[a-zA-Z]+)*\s+-[a-zA-Z]*[cf]",  # -c GNU only; -f differs
    r"\bfind\b.*\s-printf\b",
    r"\bhead\s+-n\s*-\d",
    r"\bgensub\s*\(",
    r"\bcp(?:\s+-[a-zA-Z]+)*\s+-[a-zA-Z]*T",
    r"(?:^|[\s|;&(`])tac(?=$|[\s|;&)`])",
]
RULES = {"bash4": BASH4, "arrays": ARRAYS, "not_portable": NOT_PORTABLE}


def parse_diff(text):
    """{path: {"added": [lines], "removed": [lines]}} from a git diff."""
    files, path, header = {}, None, False
    for line in text.splitlines():
        if line.startswith("diff --git "):
            found = re.match(r"diff --git a/(.*) b/(.*)$", line)
            path, header = (found.group(2) if found else None), True
            if path:
                files.setdefault(path, {"added": [], "removed": []})
        elif header:
            header = not line.startswith("@@")
        elif path and line.startswith("+"):
            files[path]["added"].append(line[1:])
        elif path and line.startswith("-"):
            files[path]["removed"].append(line[1:])
    return files


def load_quality(spec):
    quality = spec.get("quality") or {}
    for item in quality.get("done", []) + quality.get("conventions", []):
        if not item.get("path"):
            raise run.EvalError(f"task {spec['id']}: each quality done or conventions item needs a path")
        try:
            re.compile(item.get("added", ""))
        except re.error as error:
            raise run.EvalError(f"task {spec['id']}: bad regular expression {item['added']!r}: {error}")
    return quality


def show(clone, ref, env=None):
    result = run.git(clone, "show", ref, env=env, check=False)
    return result.stdout if result.returncode == 0 else None


def run_texts(clone, start, patch, paths):
    """The given files after applying a run's patch to start, without the rest of the patch."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(tmp) / "index")}
        run.git(clone, "read-tree", start, env=env)
        run.git(clone, "apply", "--cached", *[f"--include={p}" for p in paths], str(patch.resolve()), env=env)
        return {p: show(clone, f":{p}", env) for p in paths}


def shellcheck_codes(path, text, cache):
    if text is None:
        return collections.Counter()
    key = (path, text)
    if key not in cache:
        with tempfile.TemporaryDirectory() as tmp:
            file = pathlib.Path(tmp) / pathlib.PurePosixPath(path).name
            file.write_text(text)
            out = subprocess.run(["shellcheck", "-S", "warning", "-f", "gcc", str(file)],
                                 capture_output=True, text=True).stdout
        cache[key] = collections.Counter(re.findall(r"\[SC(\d+)\]", out))
    return cache[key]


def missed_items(items, files):
    """The labels of the items the change doesn't meet."""
    missed = []
    for item in items:
        paths = [p for p in files if run.matches(p, [item["path"]])]
        added = [line for p in paths for line in files[p]["added"]]
        met = bool(paths) and (not item.get("added") or any(re.search(item["added"], line) for line in added))
        if not met:
            missed.append(item["path"] + (f" ~ {item['added']}" if item.get("added") else ""))
    return missed


def grade(name, spec, quality, files, before, after, cache):
    """One quality.tsv row; before and after hold the changed shell files' text, or None."""
    row = {"run": name, "task": spec["id"]}
    done, conventions = quality.get("done", []), quality.get("conventions", [])
    missed, unmet = missed_items(done, files), missed_items(conventions, files)
    tests = [f for p, f in files.items() if run.matches(p, spec["tests"])]
    code = [f for p, f in files.items() if run.matches(p, quality.get("code", [])) and not run.matches(p, spec["tests"])]
    row.update({
        "done": len(done) - len(missed), "done_items": len(done), "missed": ";".join(missed) or "-",
        "conventions": len(conventions) - len(unmet), "conventions_items": len(conventions),
        "conventions_missed": ";".join(unmet) or "-",
        "tests_added": sum(1 for f in tests for line in f["added"] if re.match(r"\s*def test", line))
        - sum(1 for f in tests for line in f["removed"] if re.match(r"\s*def test", line)),
        "code_lines": sum(len(f["added"]) + len(f["removed"]) for f in code),
    })
    shell = [p for p in files if run.matches(p, quality.get("shell", []))]
    for rule, patterns in RULES.items():
        hits = [(p, line) for p in shell for line in files[p]["added"]
                if not line.lstrip().startswith("#") and any(re.search(pattern, line) for pattern in patterns)]
        row[rule] = len(hits)
        for p, line in hits:
            print(f"{name} {rule} {p}: {line.strip()}")
    if not shutil.which("shellcheck"):
        row["shellcheck_new"] = "-"
    else:
        new = 0
        for p in shell:
            was = shellcheck_codes(p, before.get(p), cache)
            now = shellcheck_codes(p, after.get(p), cache)
            new += sum(max(0, count - was[code]) for code, count in now.items())
        row["shellcheck_new"] = new
    return row


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Grade eval runs' diffs on what their tests don't check.",
                                     epilog="See the top of this file for the columns.")
    parser.add_argument("--task", required=True, action="extend", nargs="+", type=pathlib.Path,
                        help="task specs (one or more; repeatable)")
    parser.add_argument("--out", type=pathlib.Path, default=run.REPO / ".local_context/kit-eval/runs",
                        help="results folder (default .local_context/kit-eval/runs)")
    args = parser.parse_args(argv)
    args.out = args.out.resolve()
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        specs = {}
        for path in args.task:
            spec = run.load_task(path)
            specs[spec["id"]] = (spec, load_quality(spec))
        results = args.out / "results.tsv"
        if not results.exists():
            raise run.EvalError(f"no {results}")
        with open(results, newline="") as handle:
            runs = [r for r in csv.DictReader(handle, delimiter="\t") if r["task"] in specs]
        rows, cache = [], {}
        with tempfile.TemporaryDirectory() as tmp:
            clones = {}
            for spec, _ in specs.values():
                if spec["repo"] not in clones:
                    clones[spec["repo"]] = pathlib.Path(tmp) / f"repo{len(clones)}"
                    run.git(tmp, "clone", "--quiet", "--no-checkout", spec["repo"], str(clones[spec["repo"]]))
            for spec, quality in specs.values():
                if quality.get("real"):
                    clone = clones[spec["repo"]]
                    files = parse_diff(run.git(clone, "diff", "--no-renames", spec["start"], quality["real"]))
                    shell = [p for p in files if run.matches(p, quality.get("shell", []))]
                    before = {p: show(clone, f"{spec['start']}:{p}") for p in shell}
                    after = {p: show(clone, f"{quality['real']}:{p}") for p in shell}
                    rows.append({**grade("real", spec, quality, files, before, after, cache),
                                 "arm": "real", "setup": "-", "rep": "-"})
            for r in runs:
                spec, quality = specs[r["task"]]
                patch = args.out / r["run"] / "diff.patch"
                if not patch.exists():
                    print(f"skipped {r['run']}: no diff.patch", file=sys.stderr)
                    continue
                clone = clones[spec["repo"]]
                files = parse_diff(patch.read_text(errors="replace"))
                shell = [p for p in files if run.matches(p, quality.get("shell", []))]
                before = {p: show(clone, f"{spec['start']}:{p}") for p in shell}
                after = run_texts(clone, spec["start"], patch, shell) if shell else {}
                rows.append({**grade(r["run"], spec, quality, files, before, after, cache),
                             "arm": r["arm"], "setup": r["setup"], "rep": r["rep"]})
    except run.EvalError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    with open(args.out / "quality.tsv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Graded {len(rows)} rows: {args.out / 'quality.tsv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
