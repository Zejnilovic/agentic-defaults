"""Hidden behavior tests for agd issue #11, `agd uninstall`. Each test names the issue's words it checks.

Not checked, because the issue leaves them open: the answers in a terminal and their order, any question
beyond "one question per file", the exit code when it stops, and the wording of the list and summary.
"""

from tests.eval_agd import Case, write


class UninstallTest(Case):
    """Two sources installed, two kit files changed, a project file in a kit folder, and an ignore file."""

    OURS = ".claude/agents/ours.md"

    def setUp(self):
        super().setUp()
        self.release("1.0.0")
        self.init()
        self.init(str(self.team()))
        write(self.project, self.DEV, self.read(self.DEV).replace("Developer rules.", "Our rules."))
        write(self.project, self.FLASK, self.read(self.FLASK).replace("Flask.\n", "Our Flask.\n"))
        write(self.project, self.OURS, "Ours.\n")
        write(self.project, ".agd-ignore", "docs/never.md\n")
        self.before = self.files()
        self.cache_before = self.files(self.cache)

    def test_without_a_terminal_it_lists_what_it_will_do_and_stops_without_yes(self):
        # "Lists what it will do first: files to delete (unchanged kit files), files you changed, and
        # .agd.lock." "without a terminal it stops unless --yes" "writes nothing before the answers"
        result = self.agd("uninstall")
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        for rel in ("AGENTS.md", self.TEAM, self.DEV, self.FLASK, ".agd.lock"):
            self.assertIn(rel, output)
        self.assertEqual(self.files(), self.before)

    def test_yes_deletes_unchanged_kit_files_of_every_source_and_keeps_changed_ones(self):
        # "removes every source" "Unchanged kit files are deleted, and folders left empty by that"
        # "--yes, which keeps every changed file" "Removes .agd.lock at the end. Leaves .agd-ignore
        # (the project wrote it) and the cache." "Prints a summary: deleted, kept"
        # AGENTS.md may go either way: it is the blob agd installed, but it has a "This project" section,
        # which `source remove` keeps as the project's, and the issue says "as `source remove` does".
        result = self.agd("uninstall", "--yes")
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        for rel in ("CLAUDE.md", self.TEAM, ".claude/skills/implementation/SKILL.md",
                    ".claude/skills/react/SKILL.md"):
            self.assertFalse((self.project / rel).exists(), rel)
        self.assertFalse((self.project / ".claude/skills").exists())
        self.assertEqual(self.read(self.OURS), "Ours.\n")
        self.assertIn("Our rules.", self.read(self.DEV))
        self.assertIn("Our Flask.", self.read(self.FLASK))
        self.assertFalse((self.project / ".agd.lock").exists())
        self.assertEqual(self.read(".agd-ignore"), "docs/never.md\n")
        # "Leaves ... the cache": nothing in it is removed. A fetch may still update it; the issue allows that.
        self.assertLessEqual(set(self.cache_before), set(self.files(self.cache)))
        for rel in (self.DEV, self.FLASK):
            self.assertIn(rel, output)
