"""Hidden behavior tests for agd issue #8, `agd check`. Each test names the issue's words it checks.

Not checked, because the issue leaves them open: the wording and format of each line, whether a folder
listed without "/" is a problem, and what happens outside a source checkout.
"""

from tests.eval_agd import AGD, BASH, Case, run, write

CORE = "pack core\n  AGENTS.md\n  CLAUDE.md\n  .claude/agents/developer.md\n  .claude/skills/implementation/\n"
REST = ("pack flask requires core\n  .claude/agents/flask-developer.md\n  .claude/skills/flask/\n"
        "pack react requires core\n  .claude/agents/react-developer.md\n  .claude/skills/react/\n")


class CheckTest(Case):
    def setUp(self):
        super().setUp()
        self.release("1.0.0")

    def check(self, packs=None, files=None, here=False):
        """Changes the source's working tree without committing, and runs agd check on it."""
        if packs is not None:
            write(self.source, "packs.txt", packs)
        for rel, text in (files or {}).items():
            write(self.source, rel, text)
        args = [BASH, str(AGD), "check"] + ([] if here else [str(self.source)])
        return run(args, self.source if here else self.base, self.env)

    def state(self):
        return (run(["git", "status", "--porcelain", "--ignored"], self.source).stdout,
                run(["git", "for-each-ref"], self.source).stdout, self.files(self.source))

    def test_a_clean_source_passes_and_nothing_is_written_or_fetched(self):
        # "checks a source checkout, read-only" "Nothing is fetched."
        before = self.state()
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.state(), before)
        self.assertFalse(self.cache.exists())

    def test_the_current_folder_is_the_default(self):
        # "`agd check [<folder>]` (default: the current folder)"
        self.assertEqual(self.check(here=True).returncode, 0)
        result = self.check(CORE.replace("CLAUDE.md", "CLAUD.md") + REST, here=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_each_problem_fails_the_check(self):
        # "prints one line per problem; exits 1 when there is any" and the list of checks. It checks the
        # working tree, not a tag: every case below is uncommitted.
        cases = {
            # "Every path in a pack exists under the root"
            "missing path": (CORE.replace("CLAUDE.md", "CLAUD.md") + REST, {}, "CLAUD.md"),
            # "a path ending in `/` is a folder"
            "file listed as a folder": (CORE.replace("CLAUDE.md", "CLAUDE.md/") + REST, {}, "CLAUDE.md"),
            # "No file is in two packs"
            "file in two packs": (CORE + REST + "pack extra\n  AGENTS.md\n", {}, "AGENTS.md"),
            # "`requires` names a pack of this source, or `<source>:<pack>`"
            "unknown required pack": (CORE + REST.replace("requires core", "requires nosuch", 1), {}, "nosuch"),
            # "No `requires` cycle."
            "cycle": (CORE.replace("pack core", "pack core requires react") + REST, {}, None),
            # "`packs.txt` parses: `pack` lines, indented paths under a pack"
            "path outside a pack": ("  AGENTS.md\n" + CORE + REST, {}, None),
            "bad pack line": (CORE + REST.replace("pack flask requires core", "pack flask needs core"), {}, None),
            # "No path agd refuses (spaces, quotes, backslashes)." Spaces only: the real commit, and agd 0.5.3,
            # miss a `"` or `\` in a file under a listed folder, because git quotes such paths.
            "space in a path": (None, {"kit/.claude/skills/flask/my notes.md": "x\n"}, "my notes.md"),
            # "the working tree's `min-agd` isn't newer than this agd"
            "newer min-agd": ("min-agd 99.0.0\n" + CORE + REST, {}, None),
        }
        for name, (packs, files, named) in cases.items():
            with self.subTest(name):
                run(["git", "checkout", "-q", "--", "."], self.source)
                run(["git", "clean", "-qfd"], self.source)
                result = self.check(packs, files)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 1, output)
                if named:
                    self.assertIn(named, output)

    def test_two_problems_are_two_lines(self):
        # "prints one line per problem"
        result = self.check(CORE.replace("CLAUDE.md", "CLAUD.md") + REST.replace("requires core", "requires nosuch", 1))
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, output)
        lines = output.splitlines()
        missing = [i for i, line in enumerate(lines) if "CLAUD.md" in line]
        unknown = [i for i, line in enumerate(lines) if "nosuch" in line]
        self.assertTrue(missing and unknown, output)
        self.assertNotEqual(set(missing), set(unknown), output)

    def test_warnings_dont_fail_the_check(self):
        # "an unknown one is a warning" "files in no pack are listed as a warning" "`<source>:<pack>` (not
        # checked further: the other source may not be at hand)"
        packs = ("future-line yes\n" + CORE + REST.replace("  .claude/agents/react-developer.md\n", "")
                 .replace("pack react requires core", "pack react requires other-source:core"))
        result = self.check(packs)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("react-developer.md", output)

    def test_a_source_needs_a_release_tag(self):
        # "At least one `v<major.minor.patch>` tag"
        run(["git", "tag", "-d", "v1.0.0"], self.source)
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
