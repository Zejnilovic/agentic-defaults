"""A stand-in for Claude Code in the eval runner's tests: no model, no network.

It records what it sees in the work folder as one JSON line in $FAKE_AGENT_LOG,
changes files as $FAKE_AGENT_MODE says, writes a session log under
$CLAUDE_CONFIG_DIR the way Claude Code does, and prints a result like
`claude -p --output-format json`. $FAKE_AGENT_PROBE names a commit it looks for.
"""

import json
import os
import pathlib
import subprocess
import sys
import time

if sys.argv[1:] == ["--version"]:
    print("9.9.9 (Fake Code)")
    sys.exit(0)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def observe():
    files = []
    for root, dirs, names in os.walk("."):
        dirs[:] = [d for d in dirs if d != ".git"]
        files += [os.path.relpath(os.path.join(root, n), ".").replace(os.sep, "/") for n in names]
    agents = pathlib.Path("AGENTS.md")
    models = {}
    for path in sorted(pathlib.Path(".claude/agents").glob("*.md")):
        models[path.name] = [line for line in path.read_text().splitlines() if line.startswith("model:")]
    probe = os.environ.get("FAKE_AGENT_PROBE")
    return {
        "argv": sys.argv[1:],
        "files": sorted(files),
        "agents_md": agents.read_text() if agents.exists() else None,
        "agent_models": models,
        "head_subject": git("log", "-1", "--format=%s").stdout.strip(),
        "commits": git("rev-list", "--count", "HEAD").stdout.strip(),
        "status": git("status", "--porcelain").stdout,
        "refs": git("for-each-ref", "--format=%(refname)").stdout.split(),
        "remotes": git("remote").stdout.split(),
        "probe_found": bool(probe) and git("cat-file", "-e", probe + "^{commit}").returncode == 0,
        "config_dir": os.environ.get("CLAUDE_CONFIG_DIR"),
    }


def assistant(message_id, usage, tools, model="claude-fake"):
    content = [{"type": "tool_use", "id": f"t-{name}", "name": name, "input": data} for name, data in tools]
    return {"type": "assistant", "message": {"id": message_id, "model": model, "usage": usage, "content": content}}


def write_session(session_id):
    folder = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "-work"
    folder.mkdir(parents=True, exist_ok=True)
    second = {"input_tokens": 5, "cache_creation_input_tokens": 20, "cache_read_input_tokens": 2000, "output_tokens": 30}
    entries = [
        {"type": "user", "message": {"role": "user", "content": "task"}},
        assistant(
            "m1",
            {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 50},
            [("Read", {"file_path": "/work/CONTEXT.md"}), ("Skill", {"skill": "tdd"})],
        ),
        # Claude Code logs one entry per content block, so one API call can appear twice.
        assistant("m2", second, [("Agent", {"subagent_type": "developer", "prompt": "step 1"})]),
        assistant("m2", second, [("Bash", {"command": "bash .claude/skills/context-md/check.sh"})]),
        assistant("m3", {"input_tokens": 999, "output_tokens": 999}, [], model="<synthetic>"),
    ]
    lines = [json.dumps(e) for e in entries] + ["not json"]
    (folder / f"{session_id}.jsonl").write_text("\n".join(lines) + "\n")
    subagents = folder / session_id / "subagents"
    subagents.mkdir(parents=True)
    sub = assistant(
        "s1",
        {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 200, "output_tokens": 20},
        [("Edit", {"file_path": "src/feature.py"})],
    )
    (subagents / "agent-1.jsonl").write_text(json.dumps(sub) + "\n")


log = os.environ.get("FAKE_AGENT_LOG")
if log:
    with open(log, "a") as handle:
        handle.write(json.dumps(observe()) + "\n")

mode = os.environ.get("FAKE_AGENT_MODE", "noop")
if mode == "garbage":
    print("oops")
    sys.exit(1)
if mode == "limit":
    # The plan's usage limit, hit after some requests.
    write_session("s-123")
    print(json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True,
                      "api_error_status": 429, "result": "Claude AI usage limit reached.",
                      "session_id": "s-123", "total_cost_usd": 0.1}))
    sys.exit(1)
if mode == "sleep":
    write_session("s-123")
    time.sleep(30)
if mode == "solve":
    pathlib.Path("src/feature.py").write_text("def feature():\n    return 42\n")
if mode == "break_tests":
    test = pathlib.Path("tests/test_app.py")
    test.write_text("".join(line for line in test.read_text().splitlines(True) if "assertTrue" not in line))
if mode == "extend_tests":
    # A fair edit of an existing test: a line changes, no assertion or test goes.
    test = pathlib.Path("tests/test_app.py")
    test.write_text(test.read_text().replace("self.assertEqual(app(), 1)", "self.assertEqual(app(), 1, 'app')"))
if mode == "drop_test":
    test = pathlib.Path("tests/test_app.py")
    test.write_text(test.read_text().split("    def test_app")[0] + "    pass\n")
if mode == "out_of_scope":
    pathlib.Path("README.md").write_text("# Changed\n")

write_session("s-123")
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "Done.",
                  "session_id": "s-123", "total_cost_usd": 0.5, "num_turns": 3}))
