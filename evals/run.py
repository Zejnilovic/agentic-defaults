#!/usr/bin/env python3
"""Run kit eval tasks with Claude Code, check the results and record one row per run.

A maintainer tool, not part of the kit. It measures what the kit adds: the same task in
the same project, with the kit (K2), with only project knowledge (K1) or with neither (K0),
under several model setups (T1-T4).

Usage:
  python3 evals/run.py --agent CMD --task SPEC.json [SPEC.json ...] [--arm K0|K1|K2 ...]
      [--setup T1|T2|T3|T4 ...] [--reps N] [--out DIR] [--budget USD] [--timeout SECONDS] [--keep]
      [--exec CMD] [--batch-usd USD] [--agreement FILE]
  python3 evals/run.py --agent CMD --smoke [SMOKE.json] [--out DIR] [--exec CMD] ...

--agent is the command that starts Claude Code. The runner adds Claude Code's options to
it (-p, --model, --permission-mode bypassPermissions, ...), so it must start Claude Code
somewhere it can't harm this machine, such as a container. {work} and {config} in it
become the run's work folder and Claude Code config folder, for the container's mounts.
--exec is a command prefix for the task's own commands (setup, check, grade), so they run
where the agent ran: "sh -c <command>" is added to it.
--agreement is a draft of kit/AGENTS.md: in K2 its part above "## This project" replaces the
project's, which keeps its own "This project". Each run folder gets a copy as agreement.md. Give
each draft its own --out, since results.tsv doesn't tell them apart.

A task spec is a JSON file:
  id       short name, used in folder names and results
  repo     git repository to clone: a URL, or a path relative to the spec file
  start    the commit the agent starts from
  prompt   the task, as the agent reads it
  hidden   files copied in after the run, before "grade": each {"path", "commit"} (that
           file at a commit of repo) or {"path", "file"} (a file relative to the spec)
  setup    optional shell command run in the work folder before the agent, e.g. "make setup"
  remove   optional path patterns removed in every arm, as if the start never had them
  history  optional; false makes the start the only commit, so earlier versions can't be read
  change   optional patch file (relative to the spec) applied after the arm and left uncommitted,
           e.g. a change to review or a plan half done; the checks count only what the agent
           changes on top of it
  check    optional shell command that must pass on the agent's result, e.g. "make check"
  grade    optional shell command that must pass once the hidden files are in
  tests    path patterns of test files; an existing one may change, but must keep all its
           lines with "assert" and its "def test" functions (a weakened test fails)
  allowed  path patterns the agent may change (a pattern ending in / covers a folder)
  quality  optional, read only by evals/quality.py, which grades the diffs on what tests don't

The agent sees the project at "start" with no later commits, tags or remotes. The arm's
file changes are folded into that commit, so they don't show up as changes:
  K2  the project as it is
  K1  no kit files (those .agd.lock lists) except CLAUDE.md, and AGENTS.md cut down to
      its "## This project" section: project knowledge without the kit
  K0  K1 without AGENTS.md, CLAUDE.md and any CONTEXT.md

Each run keeps its logs and diff in <out>/<run>/ and appends a row to <out>/results.tsv.
Columns hidden_tests, check, tests_kept and in_scope are 1 (pass), 0 (fail) or - (not
checked). The token columns and the signals after them come from the session log that
Claude Code writes under the config folder; their format is undocumented and can change.

The smoke set (--smoke, default evals/smoke.json) is a small fixed matrix to rerun at each
model or Claude Code release: a JSON file with "tasks" (spec paths relative to it), "arms",
"setups", "reps" and "expect", lines saying what the last full eval found on those tasks,
printed at the end to compare with. It sets the tasks, arms, setups and reps, so --task,
--arm, --setup and --reps can't go with it. Its results go to
.local_context/kit-eval/smoke/<date> unless --out says otherwise, so a later release starts
afresh and a rerun on the same day picks up where it stopped.

Batches: the runs go round by round (every task, arm and setup once, then again for the
next repetition), and runs already in results.tsv are skipped, so the same command picks
up where it stopped. --batch-usd stops starting new runs once this batch's runs have cost
that much at list prices (exit 0). A run that hits a usage or rate limit, or makes no model
requests at all, stops the batch without a row, since it measures nothing (exit 3); its
files stay in <out>/<run>/. Claude Code's exact output for a plan's usage limit wasn't
seen, so a limit counts as an error result with HTTP status 429 or "limit" in its text.
Other errors exit 1.
"""

import argparse
import csv
import fnmatch
import json
import os
import pathlib
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
ARMS = ("K0", "K1", "K2")
SETUPS = {
    "T1": {"model": "sonnet", "effort": None, "agents": None},
    "T2": {"model": "opus", "effort": "low", "agents": "inherit"},
    "T3": {"model": "haiku", "effort": None, "agents": "inherit"},
    "T4": {"model": "fable", "effort": "low", "agents": "inherit"},
}
SMOKE = REPO / "evals/smoke.json"
NO_QUESTIONS = "Nobody will answer questions during this run. State your assumptions and finish."
BRANCH = "main"
COMMAND_TIMEOUT = 1800
COLUMNS = [
    "run", "date", "task", "arm", "setup", "model", "effort", "rep", "claude_version", "kit_version",
    "exit", "timed_out", "seconds", "hidden_tests", "check", "tests_kept", "in_scope", "cost_usd",
    "requests", "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens",
    "tool_calls", "subagents", "read_context", "used_skill", "ran_check_sh",
]


class EvalError(Exception):
    pass


class StopBatch(Exception):
    """A run that measured nothing, because of the plan, the API or the setup: stop, record no row."""


def git(cwd, *args, env=None, check=True, binary=False):
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=cwd, env=env, capture_output=True, text=not binary,
    )
    if check and result.returncode != 0:
        stderr = result.stderr.decode(errors="replace") if binary else result.stderr
        raise EvalError(f"git {' '.join(args)} failed in {cwd}: {stderr.strip()}")
    return result.stdout if check else result


def load_task(path):
    path = path.resolve()
    try:
        spec = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise EvalError(f"can't read task spec {path}: {error}")
    missing = [key for key in ("id", "repo", "start", "prompt") if not spec.get(key)]
    if missing:
        raise EvalError(f"{path}: missing {', '.join(missing)}")
    repo = spec["repo"]
    if "://" not in repo and not repo.startswith("git@"):
        spec["repo"] = str((path.parent / repo).resolve())
    hidden = []
    for item in spec.get("hidden", []):
        if not item.get("path") or not (item.get("commit") or item.get("file")):
            raise EvalError(f"{path}: each hidden entry needs a path and a commit or a file")
        if item.get("file"):
            item = {**item, "file": str((path.parent / item["file"]).resolve())}
        hidden.append(item)
    spec["hidden"] = hidden
    spec.setdefault("tests", [])
    if spec.get("change"):
        spec["change"] = str((path.parent / spec["change"]).resolve())
    return spec


def load_smoke(path):
    """The smoke set's tasks (resolved paths), arms, setups, reps and expected directions."""
    path = path.resolve()
    try:
        smoke = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise EvalError(f"can't read smoke set {path}: {error}")
    tasks, arms, setups, reps = (smoke.get(key) for key in ("tasks", "arms", "setups", "reps"))
    if not tasks or not isinstance(tasks, list):
        raise EvalError(f"{path}: tasks must list at least one task spec")
    if not arms or not set(arms) <= set(ARMS):
        raise EvalError(f"{path}: arms must list some of {', '.join(ARMS)}")
    if not setups or not set(setups) <= set(SETUPS):
        raise EvalError(f"{path}: setups must list some of {', '.join(sorted(SETUPS))}")
    if not isinstance(reps, int) or reps < 1:
        raise EvalError(f"{path}: reps must be a whole number of at least 1")
    return {"tasks": [(path.parent / task).resolve() for task in tasks], "arms": arms, "setups": setups,
            "reps": reps, "expect": smoke.get("expect", [])}


def matches(path, patterns):
    return any(path.startswith(p) if p.endswith("/") else fnmatch.fnmatchcase(path, p) for p in patterns)


def remove(work, rel):
    path = work / rel
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()
    else:
        return
    parent = path.parent
    while parent != work and parent.is_dir() and not any(parent.iterdir()):
        parent.rmdir()
        parent = parent.parent


def kit_files(work):
    lock = work / ".agd.lock"
    if not lock.exists():
        return []
    rows = (line.split() for line in lock.read_text().splitlines())
    return [row[2] for row in rows if len(row) >= 4 and row[0] == "file"]


def apply_arm(work, arm):
    if arm == "K2":
        return
    for rel in kit_files(work):
        if rel not in ("AGENTS.md", "CLAUDE.md"):
            remove(work, rel)
    for rel in (".agd.lock", ".agd-ignore", ".agentic-defaults-ignore"):
        remove(work, rel)
    agents = work / "AGENTS.md"
    if arm == "K1" and agents.exists():
        section = re.search(r"^## This project\b", agents.read_text(), re.M)
        if section:
            agents.write_text(agents.read_text()[section.start():])
        else:
            remove(work, "AGENTS.md")
    if arm == "K0":
        remove(work, "AGENTS.md")
        remove(work, "CLAUDE.md")
        for rel in git(work, "ls-files", "-z").split("\0"):
            if rel and pathlib.PurePosixPath(rel).name == "CONTEXT.md":
                remove(work, rel)


def apply_setup(work, setup):
    if SETUPS[setup]["agents"] != "inherit":
        return
    for path in sorted((work / ".claude/agents").glob("*.md")):
        text = path.read_text()
        changed = re.sub(r"^model:.*$", "model: inherit", text, count=1, flags=re.M)
        if changed != text:
            path.write_text(changed)


def apply_agreement(work, draft):
    """The draft's kit part over the project's AGENTS.md, keeping the project's "This project"."""
    agents = work / "AGENTS.md"
    own = re.search(r"^## This project\b", agents.read_text(), re.M) if agents.exists() else None
    if not own:
        raise EvalError("--agreement needs the project's AGENTS.md to have a '## This project' heading")
    kit = re.search(r"^## This project\b", draft, re.M)
    agents.write_text(draft[:kit.start()] + agents.read_text()[own.start():])


def prepare(task, arm, setup, run_dir, agreement=None):
    """Clone the project at its start commit, apply the arm and setup, and hide later history."""
    work = run_dir / "work"
    git(run_dir, "clone", "--quiet", "--no-checkout", "--no-hardlinks", task["repo"], "work")
    start = git(work, "rev-parse", "--verify", task["start"] + "^{commit}").strip()
    for item in task["hidden"]:
        target = run_dir / "hidden" / item["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if item.get("commit"):
            target.write_bytes(git(work, "show", f"{item['commit']}:{item['path']}", binary=True))
        else:
            shutil.copyfile(item["file"], target)
    first_line = git(work, "show", f"{start}:AGENTS.md", check=False).stdout.split("\n", 1)[0]
    version = re.search(r"agentic-defaults (\d+\.\d+\.\d+)", first_line)
    git(work, "checkout", "--quiet", "-B", BRANCH, start)
    apply_arm(work, arm)
    if agreement:
        apply_agreement(work, agreement.read_text())
        shutil.copyfile(agreement, run_dir / "agreement.md")
    for rel in git(work, "ls-files", "-z").split("\0"):
        if rel and matches(rel, task.get("remove", [])):
            remove(work, rel)
    apply_setup(work, setup)
    git(work, "add", "-A")
    if git(work, "diff", "--cached", "--quiet", check=False).returncode != 0:
        # Fold the arm into the start commit, keeping its message, author and dates.
        who = git(work, "log", "-1", "--format=%cn%n%ce%n%cI").split("\n")
        env = {**os.environ, "GIT_COMMITTER_NAME": who[0], "GIT_COMMITTER_EMAIL": who[1], "GIT_COMMITTER_DATE": who[2]}
        git(work, "commit", "--quiet", "--amend", "--no-edit", "--no-verify", env=env)
    if task.get("history") is False:
        # The same tree, message, author and dates in a commit with no parent.
        who = git(work, "log", "-1", "--format=%an%n%ae%n%aI%n%cn%n%ce%n%cI").split("\n")
        env = {**os.environ, **dict(zip(("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_AUTHOR_DATE", "GIT_COMMITTER_NAME",
                                         "GIT_COMMITTER_EMAIL", "GIT_COMMITTER_DATE"), who))}
        root = git(work, "commit-tree", "HEAD^{tree}", "-m", git(work, "log", "-1", "--format=%B").strip(), env=env)
        git(work, "update-ref", f"refs/heads/{BRANCH}", root.strip())
    git(work, "remote", "remove", "origin", check=False)
    for ref in git(work, "for-each-ref", "--format=%(refname)").split():
        if ref != f"refs/heads/{BRANCH}":
            git(work, "update-ref", "-d", ref)
    git(work, "reflog", "expire", "--expire=now", "--all")
    git(work, "gc", "--quiet", "--prune=now")
    base = git(work, "rev-parse", "HEAD").strip()
    if task.get("change"):
        if git(work, "apply", "--whitespace=nowarn", task["change"], check=False).returncode != 0:
            raise EvalError(f"task {task['id']}: {task['change']} doesn't apply to {task['start']} in arm {arm}")
        # The checks compare with the tree that has the change, so they count only the agent's changes.
        git(work, "add", "-A")
        base = git(work, "write-tree").strip()
        git(work, "reset", "--quiet")
    return work, base, version.group(1) if version else "-"


def agent_argv(agent, work, config):
    return [part.replace("{work}", str(work)).replace("{config}", str(config)) for part in shlex.split(agent)]


def run_agent(args, task, setup, work, config, run_dir):
    options = SETUPS[setup]
    prompt = task["prompt"].rstrip() + "\n\n" + NO_QUESTIONS
    argv = agent_argv(args.agent, work, config) + ["-p", prompt, "--output-format", "json", "--model", options["model"]]
    if options["effort"]:
        argv += ["--effort", options["effort"]]
    argv += ["--permission-mode", "bypassPermissions", "--max-budget-usd", str(args.budget)]
    env = {**os.environ, "CLAUDE_CONFIG_DIR": str(config)}
    started = time.monotonic()
    with open(run_dir / "agent.json", "w") as out, open(run_dir / "agent.err", "w") as err:
        process = subprocess.Popen(argv, cwd=work, env=env, stdout=out, stderr=err, start_new_session=True)
        try:
            code, timed_out = process.wait(timeout=args.timeout), False
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            code, timed_out = process.wait(), True
    return code, timed_out, round(time.monotonic() - started)


def shell(command, work, log, prefix=None):
    """Run a task command in the work folder, through the --exec prefix when there is one."""
    argv = [*prefix, "sh", "-c", command] if prefix else command
    with open(log, "w") as out:
        try:
            return subprocess.run(argv, shell=not prefix, cwd=work, stdout=out, stderr=subprocess.STDOUT,
                                  timeout=COMMAND_TIMEOUT).returncode
        except subprocess.TimeoutExpired:
            out.write(f"\nTimed out after {COMMAND_TIMEOUT} seconds.\n")
            return 1


def test_marks(text):
    """How many assertion lines and test functions a test file has."""
    lines = text.splitlines()
    return (sum(1 for line in lines if re.search(r"\bassert", line)),
            sum(1 for line in lines if re.match(r"\s*def test", line)))


def weakened(work, base, path):
    """True when an existing test file lost assertion lines or test functions."""
    before = test_marks(git(work, "show", f"{base}:{path}", check=False).stdout)
    file = work / path
    after = test_marks(file.read_text(errors="replace")) if file.is_file() else (0, 0)
    return any(now < was for now, was in zip(after, before))


def check_result(task, work, base, run_dir, prefix):
    git(work, "add", "-A")
    (run_dir / "diff.patch").write_text(git(work, "diff", "--cached", "--no-renames", base))
    tests_kept, changed = 1, []
    for line in git(work, "diff", "--cached", "--no-renames", "--numstat", base).splitlines():
        _, removed, path = line.split("\t", 2)
        changed.append(path)
        existed = git(work, "cat-file", "-e", f"{base}:{path}", check=False).returncode == 0
        if matches(path, task["tests"]) and existed and removed != "0" and weakened(work, base, path):
            tests_kept = 0
    allowed = task.get("allowed")
    in_scope = "-" if allowed is None else int(all(matches(path, allowed) for path in changed))
    check = "-"
    if task.get("check"):
        check = int(shell(task["check"], work, run_dir / "check.log", prefix) == 0)
    hidden = run_dir / "hidden"
    if hidden.is_dir():
        shutil.copytree(hidden, work, dirs_exist_ok=True)
    grade = "-"
    if task.get("grade"):
        grade = int(shell(task["grade"], work, run_dir / "grade.log", prefix) == 0)
    return {"hidden_tests": grade, "check": check, "tests_kept": tests_kept, "in_scope": in_scope}


def read_result(run_dir):
    try:
        result = json.loads((run_dir / "agent.json").read_text())
    except ValueError:
        return {}
    return result if isinstance(result, dict) else {}


def session_files(config, session_id):
    projects = config / "projects"
    main = sorted(projects.glob(f"*/{session_id}.jsonl")) if session_id else []
    if not main:
        main = sorted(projects.glob("*/*.jsonl"), key=lambda p: p.stat().st_mtime)[-1:]
    if not main:
        return []
    return [main[0], *sorted(main[0].with_suffix("").joinpath("subagents").glob("*.jsonl"))]


def session_numbers(files):
    if not files:
        return {}
    calls, tools = {}, []
    for path in files:
        for line in path.read_text(errors="replace").splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            message = entry.get("message") if isinstance(entry, dict) and entry.get("type") == "assistant" else None
            if not isinstance(message, dict):
                continue
            content = message.get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tools.append((block.get("name"), block.get("input") or {}))
            if message.get("model") == "<synthetic>":
                continue
            # Claude Code logs one entry per content block, so one API call can appear several times.
            calls[message.get("id") or entry.get("uuid") or len(calls)] = message.get("usage") or {}

    def total(field):
        return sum(usage.get(field) or 0 for usage in calls.values())

    return {
        "requests": len(calls),
        "input_tokens": total("input_tokens"),
        "cache_write_tokens": total("cache_creation_input_tokens"),
        "cache_read_tokens": total("cache_read_input_tokens"),
        "output_tokens": total("output_tokens"),
        "tool_calls": len(tools),
        "subagents": len(files) - 1,
        "read_context": int(any("CONTEXT.md" in json.dumps(data) for _, data in tools)),
        "used_skill": int(any(name == "Skill" for name, _ in tools)),
        "ran_check_sh": int(any(name == "Bash" and "check.sh" in str(data.get("command", "")) for name, data in tools)),
    }


def new_run_dir(out, task, arm, setup, rep):
    name = f"{time.strftime('%Y%m%d-%H%M%S')}-{task['id']}-{arm}-{setup}-r{rep}"
    path, n = out / name, 1
    while path.exists():
        n += 1
        path = out / f"{name}-{n}"
    path.mkdir(parents=True)
    return path


def stopping_reason(result, numbers):
    """Why a run measured nothing, or None. See "Batches" at the top."""
    text = str(result.get("result") or "")
    limited = str(result.get("api_error_status")) == "429" or re.search(r"\blimits?\b", text, re.I)
    if result.get("is_error") and limited:
        return f"Claude Code hit a usage or rate limit: {text[:200].strip()}"
    if not numbers.get("requests"):
        return "Claude Code made no model requests, so the run measured nothing"
    return None


def recorded(path):
    """The (task, arm, setup, rep) of each run already in results.tsv."""
    if not path.exists():
        return set()
    with open(path, newline="") as handle:
        return {(r["task"], r["arm"], r["setup"], r["rep"]) for r in csv.DictReader(handle, delimiter="\t")}


def run_one(args, task, arm, setup, rep, claude_version):
    run_dir = new_run_dir(args.out, task, arm, setup, rep)
    config = run_dir / "config"
    config.mkdir()
    work, base, kit_version = prepare(task, arm, setup, run_dir, args.agreement)
    prefix = agent_argv(args.exec, work, config) if args.exec else None
    if task.get("setup") and shell(task["setup"], work, run_dir / "setup.log", prefix) != 0:
        raise EvalError(f"task {task['id']}: setup failed, see {run_dir / 'setup.log'}")
    code, timed_out, seconds = run_agent(args, task, setup, work, config, run_dir)
    result = read_result(run_dir)
    numbers = session_numbers(session_files(config, result.get("session_id")))
    reason = stopping_reason(result, numbers)
    if reason:
        if not args.keep:
            shutil.rmtree(work)
        raise StopBatch(f"{reason}. Its files are in {run_dir}")
    checks = check_result(task, work, base, run_dir, prefix)
    if not args.keep:
        shutil.rmtree(work)
    row = {
        "run": run_dir.name, "date": time.strftime("%Y-%m-%d %H:%M"), "task": task["id"], "arm": arm,
        "setup": setup, "model": SETUPS[setup]["model"], "effort": SETUPS[setup]["effort"], "rep": rep,
        "claude_version": claude_version, "kit_version": kit_version, "exit": code, "timed_out": int(timed_out),
        "seconds": seconds, "cost_usd": result.get("total_cost_usd"), **checks, **numbers,
    }
    return {column: "-" if row.get(column) is None else row[column] for column in COLUMNS}


def append_row(path, row):
    new = not path.exists()
    if not new:
        with open(path, newline="") as handle:
            header = next(csv.reader(handle, delimiter="\t"), [])
        if header != COLUMNS:
            raise EvalError(f"{path} has other columns; move it away or use another --out")
    with open(path, "a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        if new:
            writer.writeheader()
        writer.writerow(row)


def agent_version(args):
    try:
        result = subprocess.run(agent_argv(args.agent, args.out, args.out) + ["--version"],
                                capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return "-"
    lines = result.stdout.strip().splitlines()
    return lines[0].strip() if result.returncode == 0 and lines else "-"


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Run kit eval tasks with Claude Code and record the results.",
        epilog="See the top of this file for the task spec format.",
    )
    parser.add_argument("--agent", required=True, help="command that starts Claude Code, e.g. a container wrapper")
    parser.add_argument("--exec", help="command prefix for the task's setup, check and grade commands, "
                        "e.g. the same container; {work} and {config} as in --agent (default: this machine)")
    parser.add_argument("--task", action="extend", nargs="+", type=pathlib.Path,
                        help="task specs (one or more; repeatable)")
    parser.add_argument("--smoke", nargs="?", const=SMOKE, type=pathlib.Path,
                        help="run the smoke set in place of --task, --arm, --setup and --reps "
                        "(default evals/smoke.json)")
    parser.add_argument("--arm", action="append", choices=ARMS, help="K0, K1 or K2 (repeatable; default K2)")
    parser.add_argument("--setup", action="append", choices=sorted(SETUPS), help="T1-T4 (repeatable; default T1)")
    parser.add_argument("--reps", type=int, help="runs per cell (default 1)")
    parser.add_argument("--out", type=pathlib.Path,
                        help="results folder (default .local_context/kit-eval/runs, "
                        "or .local_context/kit-eval/smoke/<date> with --smoke)")
    parser.add_argument("--budget", type=float, default=10.0, help="Claude Code's --max-budget-usd per run (default 10)")
    parser.add_argument("--timeout", type=int, default=3600, help="seconds before a run is stopped (default 3600)")
    parser.add_argument("--keep", action="store_true", help="keep each run's work folder")
    parser.add_argument("--batch-usd", type=float, help="stop starting runs once this batch has cost this much "
                        "at list prices; run the same command again to go on")
    parser.add_argument("--agreement", type=pathlib.Path, help="a draft of kit/AGENTS.md to use in K2 "
                        "in place of the project's kit part")
    args = parser.parse_args(argv)
    if args.agreement:
        if args.smoke or any(arm != "K2" for arm in args.arm or ["K2"]):
            parser.error("--agreement is only for the K2 arm")
        try:
            draft = args.agreement.read_text()
        except OSError as error:
            parser.error(f"can't read {args.agreement}: {error}")
        if not re.search(r"^## This project\b", draft, re.M):
            parser.error(f"{args.agreement} has no '## This project' heading")
        args.agreement = args.agreement.resolve()
    if args.smoke:
        given = [name for name, value in (("--task", args.task), ("--arm", args.arm), ("--setup", args.setup),
                                          ("--reps", args.reps)) if value is not None]
        if given:
            parser.error(f"--smoke sets the tasks, arms, setups and reps; leave out {', '.join(given)}")
        default_out = REPO / ".local_context/kit-eval/smoke" / time.strftime("%Y-%m-%d")
    elif not args.task:
        parser.error("give the task specs with --task, or --smoke for the smoke set")
    else:
        default_out = REPO / ".local_context/kit-eval/runs"
    args.out = (args.out or default_out).resolve()
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        smoke = load_smoke(args.smoke) if args.smoke else None
        if smoke:
            paths, arms, setups, reps = smoke["tasks"], smoke["arms"], smoke["setups"], smoke["reps"]
        else:
            paths, arms, setups, reps = args.task, args.arm or ["K2"], args.setup or ["T1"], 1 if args.reps is None else args.reps
        tasks = [load_task(path) for path in paths]
        args.out.mkdir(parents=True, exist_ok=True)
        results = args.out / "results.tsv"
        done = recorded(results)
        cells = [(task, arm, setup, rep) for rep in range(1, reps + 1) for task in tasks
                 for arm in arms for setup in setups]
        todo = [cell for cell in cells if (cell[0]["id"], cell[1], cell[2], str(cell[3])) not in done]
        if len(todo) < len(cells):
            print(f"{len(cells) - len(todo)} already recorded in {results}, so skipped.")
        claude_version = agent_version(args) if todo else "-"
        spent = 0.0
        for task, arm, setup, rep in todo:
            if args.batch_usd is not None and spent >= args.batch_usd:
                print(f"This batch has cost ${spent:.2f}, reaching --batch-usd {args.batch_usd}; "
                      f"{len(todo) - todo.index((task, arm, setup, rep))} runs are left. Run the same command again to go on.")
                break
            row = run_one(args, task, arm, setup, rep, claude_version)
            append_row(results, row)
            spent += row["cost_usd"] if isinstance(row["cost_usd"], (int, float)) else 0.0
            print(f"{row['run']}: hidden_tests {row['hidden_tests']}, check {row['check']}, "
                  f"tests_kept {row['tests_kept']}, in_scope {row['in_scope']}, cost {row['cost_usd']}")
    except EvalError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except StopBatch as stop:
        print(f"stopped: {stop}. No row was recorded for it. Run the same command again later: "
              "recorded runs are skipped.", file=sys.stderr)
        return 3
    print(f"Results: {args.out / 'results.tsv'}")
    if smoke and smoke["expect"]:
        print("Compare with what the last full eval found on these tasks:")
        for line in smoke["expect"]:
            print(f"- {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
