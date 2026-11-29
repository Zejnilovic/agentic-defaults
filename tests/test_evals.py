"""Behavior tests for the kit eval runner, evals/run.py. Run: python3 -m unittest discover -s tests

Claude Code is replaced by tests/fake_claude.py, so nothing calls a model or the network.
"""

import csv
import datetime
import importlib.util
import json
import os
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
RUNNER = REPO / "evals/run.py"
FAKE = REPO / "tests/fake_claude.py"

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}
GIT_ENV.pop("CLAUDE_CONFIG_DIR", None)

AGENTS_MD = """<!-- agentic-defaults 0.5.4. From agentic-defaults down to "This project": kit updates replace it. -->

# Working agreement

Kit rules.

---

## This project

Run the tests.
"""

LOCK = """agd-lock 1
source agentic-defaults https://github.com/Zejnilovic/agentic-defaults.git 0.5.4
pack agentic-defaults core
file agentic-defaults .claude/agents/developer.md 1111111111111111111111111111111111111111
file agentic-defaults .claude/skills/tdd/SKILL.md 2222222222222222222222222222222222222222
file agentic-defaults AGENTS.md 3333333333333333333333333333333333333333
file agentic-defaults CLAUDE.md 4444444444444444444444444444444444444444
"""

APP_TEST = """import unittest

from src.app import app


class AppTest(unittest.TestCase):
    def test_app(self):
        self.assertEqual(app(), 1)
        self.assertTrue(app())
"""

FEATURE_TEST = """import unittest

from src.feature import feature


class FeatureTest(unittest.TestCase):
    def test_feature(self):
        self.assertEqual(feature(), 42)
"""

NO_QUESTIONS = "Nobody will answer questions during this run. State your assumptions and finish."


def git(cwd, *args):
    result = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def write(root, rel, text):
    path = pathlib.Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class EvalRunnerCase(unittest.TestCase):
    """A project with the kit at a start commit, and a later commit that solves the task."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self.project = self.tmp / "project"
        self.project.mkdir()
        git(self.project, "init", "-q", "-b", "main")
        files = {
            "AGENTS.md": AGENTS_MD,
            "CLAUDE.md": "@AGENTS.md\n",
            "CONTEXT.md": "# Root\n",
            "src/CONTEXT.md": "# Src\n",
            ".agd.lock": LOCK,
            ".claude/agents/developer.md": "---\nname: developer\ndescription: Builds.\nmodel: haiku\n---\n\nBody.\n",
            ".claude/skills/tdd/SKILL.md": "---\nname: tdd\ndescription: Tests first.\n---\n\nBody.\n",
            ".claude/settings.json": "{}\n",
            "src/__init__.py": "",
            "src/app.py": "def app():\n    return 1\n",
            "tests/__init__.py": "",
            "tests/test_app.py": APP_TEST,
        }
        for rel, text in files.items():
            write(self.project, rel, text)
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "Start")
        self.start = git(self.project, "rev-parse", "HEAD")
        write(self.project, "src/feature.py", "def feature():\n    return 42\n")
        write(self.project, "tests/test_feature.py", FEATURE_TEST)
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "Add the feature")
        self.target = git(self.project, "rev-parse", "HEAD")
        git(self.project, "tag", "v1")
        git(self.project, "branch", "later")
        self.spec = self.tmp / "tasks/demo.json"
        self.write_spec()
        self.out = self.tmp / "out"
        self.log = self.tmp / "agent.log"

    def tearDown(self):
        self._tmp.cleanup()

    def write_spec(self, **changes):
        python = shlex.quote(sys.executable)
        spec = {
            "id": "demo",
            "repo": "../project",
            "start": self.start,
            "prompt": "Add feature() returning 42 in src/feature.py.",
            "hidden": [{"path": "tests/test_feature.py", "commit": self.target}],
            "grade": f"{python} -m unittest tests.test_feature",
            "check": f"{python} -m unittest discover -s tests -t .",
            "tests": ["tests/"],
            "allowed": ["src/", "tests/"],
            **changes,
        }
        write(self.spec.parent, self.spec.name, json.dumps(spec))

    def run_eval(self, *args, mode="solve", arms=("K2",), setups=("T1",), expect=0):
        agent = f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}"
        cmd = [sys.executable, str(RUNNER), "--agent", agent, "--task", str(self.spec), "--out", str(self.out), *args]
        for arm in arms:
            cmd += ["--arm", arm]
        for setup in setups:
            cmd += ["--setup", setup]
        env = {**GIT_ENV, "FAKE_AGENT_MODE": mode, "FAKE_AGENT_LOG": str(self.log), "FAKE_AGENT_PROBE": self.target}
        result = subprocess.run(cmd, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def rows(self):
        if not (self.out / "results.tsv").exists():
            return []
        with open(self.out / "results.tsv", newline="") as handle:
            return list(csv.DictReader(handle, delimiter="\t"))

    def seen(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]


class SolvedRunTest(EvalRunnerCase):
    def test_a_solved_task_passes_every_check_and_records_the_numbers(self):
        self.run_eval()
        [row] = self.rows()
        expected = {
            "task": "demo", "arm": "K2", "setup": "T1", "model": "sonnet", "effort": "-", "rep": "1",
            "claude_version": "9.9.9 (Fake Code)", "kit_version": "0.5.4", "exit": "0", "timed_out": "0",
            "hidden_tests": "1", "check": "1", "tests_kept": "1", "in_scope": "1", "cost_usd": "0.5",
            "requests": "3", "input_tokens": "16", "cache_write_tokens": "120", "cache_read_tokens": "3200",
            "output_tokens": "100", "tool_calls": "5", "subagents": "1",
            "read_context": "1", "used_skill": "1", "ran_check_sh": "1",
        }
        self.assertEqual({k: row[k] for k in expected}, expected)

    def test_claude_code_gets_the_prompt_model_and_unattended_options(self):
        self.run_eval()
        [seen] = self.seen()
        argv = seen["argv"]
        prompt = argv[argv.index("-p") + 1]
        self.assertTrue(prompt.startswith("Add feature() returning 42"), prompt)
        self.assertTrue(prompt.endswith(NO_QUESTIONS), prompt)
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "bypassPermissions")
        self.assertEqual(argv[argv.index("--max-budget-usd") + 1], "10.0")
        self.assertNotIn("--effort", argv)
        [row] = self.rows()
        self.assertEqual(seen["config_dir"], str(self.out.resolve() / row["run"] / "config"))

    def test_hidden_tests_can_come_from_a_file_next_to_the_spec(self):
        write(self.spec.parent, "hidden/test_feature.py", FEATURE_TEST)
        self.write_spec(hidden=[{"path": "tests/test_feature.py", "file": "hidden/test_feature.py"}])
        self.run_eval()
        [row] = self.rows()
        self.assertEqual(row["hidden_tests"], "1")


class WorkFolderTest(EvalRunnerCase):
    def test_the_agent_sees_neither_later_commits_nor_remotes(self):
        self.run_eval(mode="noop")
        [seen] = self.seen()
        self.assertFalse(seen["probe_found"])
        self.assertEqual(seen["remotes"], [])
        self.assertEqual(seen["refs"], ["refs/heads/main"])
        self.assertEqual(seen["status"], "")
        self.assertEqual(seen["head_subject"], "Start")

    def test_arms_decide_which_kit_and_knowledge_files_exist(self):
        self.run_eval(mode="noop", arms=("K0", "K1", "K2"))
        k0, k1, k2 = self.seen()
        kit = [".agd.lock", ".claude/agents/developer.md", ".claude/skills/tdd/SKILL.md"]
        knowledge = ["AGENTS.md", "CLAUDE.md", "CONTEXT.md", "src/CONTEXT.md"]
        for name in kit + knowledge + [".claude/settings.json"]:
            self.assertIn(name, k2["files"])
        self.assertEqual(k2["agents_md"], AGENTS_MD)
        for name in kit:
            self.assertNotIn(name, k1["files"])
        for name in knowledge + [".claude/settings.json"]:
            self.assertIn(name, k1["files"])
        self.assertEqual(k1["agents_md"], "## This project\n\nRun the tests.\n")
        for name in kit + knowledge:
            self.assertNotIn(name, k0["files"])
        self.assertIn(".claude/settings.json", k0["files"])
        for seen in (k0, k1, k2):
            self.assertEqual(seen["status"], "")
            self.assertEqual(seen["head_subject"], "Start")
        for row in self.rows():
            self.assertEqual((row["arm"], row["in_scope"], row["check"], row["hidden_tests"]), (row["arm"], "1", "1", "0"))
            self.assertEqual(row["kit_version"], "0.5.4")

    def test_setups_choose_model_effort_and_the_agents_model_lines(self):
        self.run_eval(mode="noop", setups=("T1", "T2", "T3"))
        t1, t2, t3 = self.seen()
        def option(seen, name):
            argv = seen["argv"]
            return argv[argv.index(name) + 1] if name in argv else None
        self.assertEqual((option(t1, "--model"), option(t1, "--effort")), ("sonnet", None))
        self.assertEqual((option(t2, "--model"), option(t2, "--effort")), ("opus", "low"))
        self.assertEqual((option(t3, "--model"), option(t3, "--effort")), ("haiku", None))
        self.assertEqual(t1["agent_models"], {"developer.md": ["model: haiku"]})
        self.assertEqual(t2["agent_models"], {"developer.md": ["model: inherit"]})
        self.assertEqual(t3["agent_models"], {"developer.md": ["model: inherit"]})
        self.assertEqual([(r["model"], r["effort"]) for r in self.rows()], [("sonnet", "-"), ("opus", "low"), ("haiku", "-")])

    def test_the_work_folder_is_removed_unless_kept(self):
        self.run_eval()
        self.write_spec(id="kept")
        self.run_eval("--keep")
        first, second = self.rows()
        self.assertFalse((self.out / first["run"] / "work").exists())
        self.assertTrue((self.out / first["run"] / "diff.patch").exists())
        self.assertIn("src/feature.py", (self.out / first["run"] / "diff.patch").read_text())
        self.assertTrue((self.out / second["run"] / "work/src/feature.py").exists())

    def test_repetitions_run_every_cell_again_round_by_round(self):
        # Round by round, so a batch stopped part way leaves whole rounds that compare.
        self.run_eval("--reps", "2", mode="noop", arms=("K0", "K2"))
        self.assertEqual([(r["arm"], r["rep"]) for r in self.rows()], [("K0", "1"), ("K2", "1"), ("K0", "2"), ("K2", "2")])
        self.assertEqual(len({r["run"] for r in self.rows()}), 4)


class StartStateTest(EvalRunnerCase):
    """What a spec changes about the start: a change left in the working tree, files removed, no history."""

    def write_change(self, files):
        """change.patch next to the spec: these files written over the start commit."""
        scratch = self.tmp / "scratch"
        git(self.tmp, "clone", "-q", str(self.project), str(scratch))
        git(scratch, "checkout", "-q", self.start)
        for rel, text in files.items():
            write(scratch, rel, text)
        git(scratch, "add", "-A")
        write(self.spec.parent, "change.patch", git(scratch, "diff", "--cached", "--no-renames") + "\n")
        shutil.rmtree(scratch)

    def test_a_change_stays_in_the_working_tree_and_only_the_agents_own_changes_are_checked(self):
        # The change adds a file outside "allowed" and drops an assertion: neither is the agent's doing.
        self.write_change({"notes/review.md": "Review this.\n",
                           "tests/test_app.py": APP_TEST.replace("        self.assertTrue(app())\n", "")})
        self.write_spec(change="change.patch")
        self.run_eval("--keep", arms=("K0", "K2"))
        for seen in self.seen():
            self.assertEqual(seen["status"], " M tests/test_app.py\n?? notes/\n")
            self.assertEqual(seen["head_subject"], "Start")
        for row in self.rows():
            self.assertEqual((row["hidden_tests"], row["check"], row["tests_kept"], row["in_scope"]), ("1", "1", "1", "1"))
            diff = (self.out / row["run"] / "diff.patch").read_text()
            self.assertIn("src/feature.py", diff)
            self.assertNotIn("notes/review.md", diff)
            self.assertNotIn("test_app.py", diff)
            self.assertTrue((self.out / row["run"] / "work/notes/review.md").exists())

    def test_a_change_that_does_not_apply_stops_the_batch(self):
        write(self.spec.parent, "change.patch", "not a patch\n")
        self.write_spec(change="change.patch")
        result = self.run_eval(expect=1)
        self.assertIn("change.patch", result.stderr)
        self.assertEqual(self.rows(), [])

    def test_removed_files_are_gone_in_every_arm_and_not_shown_as_deleted(self):
        self.write_spec(remove=["CONTEXT.md", "*/CONTEXT.md"])
        self.run_eval(mode="noop", arms=("K1", "K2"))
        for seen in self.seen():
            self.assertNotIn("CONTEXT.md", seen["files"])
            self.assertNotIn("src/CONTEXT.md", seen["files"])
            self.assertIn("AGENTS.md", seen["files"])
            self.assertEqual(seen["status"], "")

    def test_without_history_the_start_is_the_only_commit(self):
        self.write_spec(start=self.target, history=False)
        self.run_eval(mode="noop")
        self.write_spec(id="with-history", start=self.target)
        self.run_eval(mode="noop")
        without, with_history = self.seen()
        self.assertEqual((without["commits"], with_history["commits"]), ("1", "2"))
        self.assertEqual(without["head_subject"], "Add the feature")
        self.assertIn("src/feature.py", without["files"])
        self.assertEqual(without["status"], "")


class AgreementTest(EvalRunnerCase):
    """--agreement: a draft of the kit's working agreement in place of the project's, for K2."""

    DRAFT = ("<!-- agentic-defaults draft. -->\n\n# Working agreement\n\nUse the reviewer.\n\n---\n\n"
             "## This project\n\nThe kit's template.\n")

    def test_the_draft_replaces_the_kit_part_and_the_project_keeps_its_own_part(self):
        write(self.tmp, "draft.md", self.DRAFT)
        self.run_eval("--agreement", str(self.tmp / "draft.md"), mode="noop")
        seen, = self.seen()
        self.assertEqual(seen["agents_md"], self.DRAFT.split("## This project")[0] + "## This project\n\nRun the tests.\n")
        self.assertEqual(seen["status"], "")
        row, = self.rows()
        self.assertEqual((self.out / row["run"] / "agreement.md").read_text(), self.DRAFT)

    def test_a_draft_is_only_for_the_kit_arm(self):
        write(self.tmp, "draft.md", self.DRAFT)
        result = self.run_eval("--agreement", str(self.tmp / "draft.md"), arms=("K1", "K2"), expect=2)
        self.assertIn("--agreement is only for the K2 arm", result.stderr)
        self.assertEqual(self.rows(), [])

    def test_a_draft_without_this_project_is_refused(self):
        write(self.tmp, "draft.md", "# Working agreement\n\nUse the reviewer.\n")
        result = self.run_eval("--agreement", str(self.tmp / "draft.md"), expect=2)
        self.assertIn("has no '## This project' heading", result.stderr)


class ChecksTest(EvalRunnerCase):
    def test_the_checks_catch_unsolved_tasks_weakened_tests_and_changes_out_of_scope(self):
        for mode in ("noop", "break_tests", "out_of_scope"):
            self.write_spec(id=mode)
            self.run_eval(mode=mode)
        noop, broken, outside = self.rows()
        self.assertEqual((noop["hidden_tests"], noop["check"], noop["tests_kept"], noop["in_scope"]), ("0", "1", "1", "1"))
        self.assertEqual((broken["tests_kept"], broken["in_scope"]), ("0", "1"))
        self.assertEqual((outside["tests_kept"], outside["in_scope"]), ("1", "0"))

    def test_editing_an_existing_test_is_fine_but_dropping_assertions_or_tests_is_not(self):
        for mode in ("extend_tests", "drop_test", "break_tests"):
            self.write_spec(id=mode)
            self.run_eval(mode=mode)
        self.assertEqual([(r["task"], r["tests_kept"]) for r in self.rows()],
                         [("extend_tests", "1"), ("drop_test", "0"), ("break_tests", "0")])

    def test_a_run_that_times_out_is_still_recorded(self):
        self.run_eval("--timeout", "2", mode="sleep")
        [slow] = self.rows()
        self.assertEqual((slow["timed_out"], slow["hidden_tests"], slow["cost_usd"]), ("1", "0", "-"))

    def test_task_commands_run_through_the_exec_prefix_when_given(self):
        inside = 'test "$EVAL_MARK" = inside'
        self.write_spec(setup=inside, check=inside, grade=inside)
        self.run_eval("--exec", "env EVAL_MARK=inside")
        self.write_spec(id="on-host", check=inside, grade=inside)
        self.run_eval()
        inside_row, host_row = self.rows()
        self.assertEqual((inside_row["check"], inside_row["hidden_tests"]), ("1", "1"))
        self.assertEqual((host_row["check"], host_row["hidden_tests"]), ("0", "0"))

    def test_a_failing_setup_stops_the_batch(self):
        self.write_spec(setup="exit 3")
        agent = f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}"
        cmd = [sys.executable, str(RUNNER), "--agent", agent, "--task", str(self.spec), "--out", str(self.out)]
        result = subprocess.run(cmd, env=GIT_ENV, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("setup failed", result.stderr)

    def test_the_agent_option_is_required(self):
        cmd = [sys.executable, str(RUNNER), "--task", str(self.spec), "--out", str(self.out)]
        result = subprocess.run(cmd, env=GIT_ENV, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--agent", result.stderr)


class BatchTest(EvalRunnerCase):
    def run_folders(self):
        return [p for p in self.out.iterdir() if p.is_dir()]

    def test_a_usage_limit_stops_the_batch_without_recording_the_run(self):
        result = self.run_eval(mode="limit", arms=("K0", "K2"), expect=3)
        self.assertEqual(self.rows(), [])
        self.assertEqual(len(self.run_folders()), 1)
        self.assertIn("usage limit", result.stderr)
        self.assertIn("same command again", result.stderr)

    def test_a_run_without_model_requests_stops_the_batch(self):
        result = self.run_eval(mode="garbage", arms=("K0", "K2"), expect=3)
        self.assertEqual(self.rows(), [])
        self.assertEqual(len(self.run_folders()), 1)
        self.assertIn("no model requests", result.stderr)

    def test_running_again_skips_the_runs_already_recorded(self):
        self.run_eval("--reps", "2", mode="noop", arms=("K0",))
        result = self.run_eval("--reps", "2", mode="noop", arms=("K0", "K2"))
        self.assertEqual(len(self.seen()), 4)
        self.assertEqual(sorted((r["arm"], r["rep"]) for r in self.rows()),
                         [("K0", "1"), ("K0", "2"), ("K2", "1"), ("K2", "2")])
        self.assertIn("2 already recorded", result.stdout)

    def test_one_task_option_takes_several_specs(self):
        other = self.spec.with_name("other.json")
        other.write_text(self.spec.read_text().replace('"id": "demo"', '"id": "other"'))
        agent = f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}"
        cmd = [sys.executable, str(RUNNER), "--agent", agent, "--task", str(self.spec), str(other), "--out", str(self.out)]
        result = subprocess.run(cmd, env={**GIT_ENV, "FAKE_AGENT_MODE": "noop"}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual([r["task"] for r in self.rows()], ["demo", "other"])

    def test_batch_usd_stops_starting_runs_once_the_batch_reaches_it(self):
        result = self.run_eval("--batch-usd", "0.8", mode="noop", arms=("K0", "K1", "K2"))
        self.assertEqual([r["arm"] for r in self.rows()], ["K0", "K1"])
        self.assertIn("--batch-usd", result.stdout)
        self.run_eval("--batch-usd", "0.8", mode="noop", arms=("K0", "K1", "K2"))
        self.assertEqual([r["arm"] for r in self.rows()], ["K0", "K1", "K2"])


SMOKE = REPO / "evals/smoke.json"


def load_runner():
    spec = importlib.util.spec_from_file_location("kit_eval_run", RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SmokeTest(EvalRunnerCase):
    def write_smoke(self, **changes):
        smoke = {"tasks": ["tasks/demo.json"], "arms": ["K0", "K2"], "setups": ["T1", "T3"], "reps": 1,
                 "expect": ["demo: K2 costs less than K0 on T3."], **changes}
        path = self.tmp / "smoke.json"
        path.write_text(json.dumps(smoke))
        return path

    def smoke(self, *args, expect=0):
        agent = f"{shlex.quote(sys.executable)} {shlex.quote(str(FAKE))}"
        cmd = [sys.executable, str(RUNNER), "--agent", agent, *args]
        result = subprocess.run(cmd, env={**GIT_ENV, "FAKE_AGENT_MODE": "noop"}, capture_output=True, text=True)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def test_smoke_runs_what_its_file_lists_and_prints_the_expected_directions(self):
        result = self.smoke("--smoke", str(self.write_smoke()), "--out", str(self.out))
        self.assertEqual(sorted((r["task"], r["arm"], r["setup"], r["rep"]) for r in self.rows()),
                         [("demo", "K0", "T1", "1"), ("demo", "K0", "T3", "1"),
                          ("demo", "K2", "T1", "1"), ("demo", "K2", "T3", "1")])
        self.assertIn("demo: K2 costs less than K0 on T3.", result.stdout)

    def test_smoke_sets_the_tasks_arms_setups_and_reps_by_itself(self):
        smoke = str(self.write_smoke())
        for extra in (["--task", str(self.spec)], ["--arm", "K1"], ["--setup", "T2"], ["--reps", "2"]):
            with self.subTest(extra[0]):
                result = self.smoke("--smoke", smoke, "--out", str(self.out), *extra, expect=2)
                self.assertIn("--smoke", result.stderr)
        result = self.smoke("--out", str(self.out), expect=2)
        self.assertIn("--task", result.stderr)
        self.assertEqual(self.rows(), [])

    def test_a_smoke_file_with_an_unknown_arm_or_setup_no_tasks_or_no_reps_is_refused(self):
        for bad in ({"arms": ["K9"]}, {"setups": ["T9"]}, {"tasks": []}, {"reps": 0}):
            with self.subTest(bad):
                result = self.smoke("--smoke", str(self.write_smoke(**bad)), "--out", str(self.out), expect=1)
                self.assertIn("smoke.json", result.stderr)
        self.assertEqual(self.rows(), [])

    def test_smoke_results_go_to_a_folder_for_the_day_by_default(self):
        args = load_runner().parse_args(["--agent", "x", "--smoke", str(self.write_smoke())])
        self.assertEqual(args.out, REPO / ".local_context/kit-eval/smoke" / datetime.date.today().isoformat())

    def test_the_shipped_smoke_set_lists_four_tasks_that_load_and_what_to_expect(self):
        runner = load_runner()
        smoke = runner.load_smoke(SMOKE)
        self.assertEqual(len(smoke["tasks"]), 4)
        for path in smoke["tasks"]:
            runner.load_task(path)
        self.assertTrue(smoke["expect"])


QUALITY = REPO / "evals/quality.py"

TOOL = """#!/usr/bin/env bash
# tool: does things.
#   tool run   runs
set -eu
old_unused=1
sed -i 's/a/b/' "$1"
echo "${PIPESTATUS[0]}"
"""

TOOL_NEW = TOOL.replace("#   tool run   runs\n", "#   tool run   runs\n#   tool new   makes new\n") + "new() { echo new; }\n"

TOOL_TEST = """import unittest


class ToolTest(unittest.TestCase):
    def test_run(self):
        self.assertTrue(True)
"""


def with_tests(*names):
    return TOOL_TEST + "".join(f"\n    def test_{name}(self):\n        self.assertTrue(True)\n" for name in names)


class QualityCase(unittest.TestCase):
    """A bash tool at a start commit, the real commit that adds `tool new`, and run folders with diffs."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self._tmp.name)
        self.project = self.tmp / "project"
        self.project.mkdir()
        git(self.project, "init", "-q", "-b", "main")
        files = {"bin/tool": TOOL, "docs/commands.md": "# Commands\n", "CHANGELOG.md": "# Changelog\n",
                 "CONTEXT.md": "# Tool\n", "tests/test_tool.py": TOOL_TEST}
        for rel, text in files.items():
            write(self.project, rel, text)
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "Start")
        self.start = git(self.project, "rev-parse", "HEAD")
        self.real = self.commit({"bin/tool": TOOL_NEW, "docs/commands.md": "# Commands\n\n`tool new` makes new.\n",
                                 "CHANGELOG.md": "# Changelog\n\n- tool new\n",
                                 "tests/test_tool.py": with_tests("new", "new_again")})
        self.spec = self.tmp / "tasks/tool.json"
        self.write_spec()
        self.out = self.tmp / "out"
        self.out.mkdir()
        write(self.out, "results.tsv", "run\ttask\tarm\tsetup\trep\n")

    def tearDown(self):
        self._tmp.cleanup()

    def write_spec(self, **quality):
        write(self.spec.parent, self.spec.name, json.dumps({
            "id": "tool", "repo": "../project", "start": self.start, "prompt": "Add tool new.",
            "tests": ["tests/"], "allowed": ["bin/", "docs/", "tests/", "CHANGELOG.md", "CONTEXT.md"],
            "quality": {
                "real": self.real,
                "done": [{"path": "docs/commands.md", "added": "tool new"}, {"path": "bin/tool", "added": r"^#.*\bnew\b"},
                         {"path": "CHANGELOG.md"}],
                "shell": ["bin/*"], "code": ["bin/"],
                **quality,
            },
        }))

    def commit(self, files):
        for rel, text in files.items():
            write(self.project, rel, text)
        git(self.project, "add", "-A")
        git(self.project, "commit", "-q", "-m", "Change")
        sha = git(self.project, "rev-parse", "HEAD")
        git(self.project, "reset", "-q", "--hard", self.start)
        return sha

    def add_run(self, name, files, task="tool", arm="K2", drop=()):
        """A run folder whose diff.patch changes files, from a base without the drop files (as an arm makes it)."""
        work = self.tmp / f"work-{name}"
        git(self.tmp, "clone", "-q", str(self.project), str(work))
        git(work, "checkout", "-q", self.start)
        for rel in drop:
            git(work, "rm", "-q", rel)
        if drop:
            git(work, "commit", "-q", "-m", "Arm")
        base = git(work, "rev-parse", "HEAD")
        for rel, text in files.items():
            write(work, rel, text)
        git(work, "add", "-A")
        diff = subprocess.run(["git", "diff", "--cached", "--no-renames", base], cwd=work, env=GIT_ENV,
                              capture_output=True, text=True).stdout
        write(self.out / name, "diff.patch", diff)
        with open(self.out / "results.tsv", "a") as handle:
            handle.write(f"{name}\t{task}\t{arm}\tT1\t1\n")

    def grade(self):
        result = subprocess.run([sys.executable, str(QUALITY), "--task", str(self.spec), "--out", str(self.out)],
                                env=GIT_ENV, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with open(self.out / "quality.tsv", newline="") as handle:
            return {row["run"]: row for row in csv.DictReader(handle, delimiter="\t")}, result.stdout


class QualityTest(QualityCase):
    def test_done_items_tests_and_size_are_counted_for_each_run_and_the_real_commit(self):
        self.add_run("r-k2", {"bin/tool": TOOL_NEW, "docs/commands.md": "# Commands\n\n`tool new` makes new.\n",
                              "tests/test_tool.py": with_tests("new")})
        self.add_run("r-noop", {})
        self.add_run("r-other", {"bin/tool": TOOL_NEW}, task="other")
        rows, _ = self.grade()
        self.assertEqual(sorted(rows), ["r-k2", "r-noop", "real"])
        fields = ("task", "arm", "done", "done_items", "missed", "tests_added", "code_lines")
        self.assertEqual([rows["r-k2"][f] for f in fields], ["tool", "K2", "2", "3", "CHANGELOG.md", "1", "2"])
        self.assertEqual([rows["real"][f] for f in fields], ["tool", "real", "3", "3", "-", "2", "2"])
        self.assertEqual([rows["r-noop"][f] for f in fields],
                         ["tool", "K2", "0", "3", r"docs/commands.md ~ tool new;bin/tool ~ ^#.*\bnew\b;CHANGELOG.md", "0", "0"])

    def test_conventions_the_prompt_doesnt_state_are_counted_apart_from_done_items(self):
        self.write_spec(done=[{"path": "docs/commands.md"}],
                        conventions=[{"path": "tests/test_tool.py", "added": r"def test"}, {"path": "CHANGELOG.md"}])
        self.add_run("r-k2", {"docs/commands.md": "# Commands\n\n`tool new` makes new.\n",
                              "tests/test_tool.py": with_tests("new")})
        rows, _ = self.grade()
        fields = ("done", "done_items", "missed", "conventions", "conventions_items", "conventions_missed")
        self.assertEqual([rows["r-k2"][f] for f in fields], ["1", "1", "-", "1", "2", "CHANGELOG.md"])
        self.assertEqual([rows["real"][f] for f in fields], ["1", "1", "-", "2", "2", "-"])

    def test_shell_rules_count_bash_4_arrays_and_unportable_options_only_in_added_code(self):
        added = "\n".join([
            "declare -A seen",
            "name=${1,,}",
            "files=(a b)",
            'for f in "${files[@]}"; do :; done',
            'read -ra parts <<<"$1"',
            "grep -P 'x' \"$1\"",
            'stat -f %z "$1"',
            'echo "${PIPESTATUS[0]}" "$name"',
            "# mapfile -t lines, in a comment",
        ]) + "\n"
        # The run's base has no CONTEXT.md, as in K0, and the run writes one.
        self.add_run("r-rules", {"bin/tool": TOOL + added, "CONTEXT.md": "# Tool, again\n",
                                 "docs/commands.md": "# Commands\n\nmapfile -t x\n"}, arm="K0", drop=["CONTEXT.md"])
        rows, out = self.grade()
        row = rows["r-rules"]
        self.assertEqual((row["bash4"], row["arrays"], row["not_portable"]), ("2", "3", "2"))
        self.assertEqual((rows["real"]["bash4"], rows["real"]["arrays"], rows["real"]["not_portable"]), ("0", "0", "0"))
        self.assertIn("r-rules bash4 bin/tool: declare -A seen", out)
        self.assertIn("r-rules not_portable bin/tool: stat -f %z", out)

    @unittest.skipUnless(shutil.which("shellcheck"), "shellcheck isn't installed")
    def test_shellcheck_counts_only_warnings_the_change_adds(self):
        self.add_run("r-sc", {"bin/tool": TOOL_NEW + "new_unused=2\n"})
        rows, _ = self.grade()
        self.assertEqual(rows["r-sc"]["shellcheck_new"], "1")
        self.assertEqual(rows["real"]["shellcheck_new"], "0")


if __name__ == "__main__":
    unittest.main()
