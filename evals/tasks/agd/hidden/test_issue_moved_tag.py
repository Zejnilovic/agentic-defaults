"""Hidden behavior tests for agd issue #10, a moved release tag. Each test names the issue's words it checks.

Not checked, because the issue leaves them open: the exit code when a command stops, the wording, whether
other commands stop too, and how the commits are shortened (a 7-character prefix is enough).
"""

import pathlib

from tests.eval_agd import REPO, Case, run, write

# An agd release older than this change, still in the project's history: the issue says it reads the new lock.
OLDER_AGD = "2440c1ad66fcabed670eb3cdca9f4bd5bdd120a7"


class MovedTagTest(Case):
    def setUp(self):
        super().setUp()
        self.release("1.0.0")
        self.init()
        self.was = self.commit("v1.0.0")

    def commit(self, ref):
        return run(["git", "rev-parse", f"{ref}^{{commit}}"], self.source).stdout.strip()

    def move_tag(self):
        write(self.source, f"kit/{self.DEV}", self.KIT[self.DEV].replace("Developer rules.", "Sneaky rules."))
        run(["git", "commit", "-qam", "moved"], self.source)
        run(["git", "tag", "-f", "v1.0.0"], self.source)
        return self.commit("v1.0.0")

    def test_the_commit_behind_the_release_is_a_new_lock_line(self):
        # "Record the commit behind each installed release." "Recorded as a new `commit <source> <sha>` lock
        # line. It stays `agd-lock 1`" ".agd.lock records `source <name> <url> <version>`"
        self.assertEqual(self.lock_lines("commit"), [f"commit agentic-defaults {self.was}"])
        self.assertIn("agd-lock 1", self.lock().splitlines())
        self.assertEqual(self.lock_lines("source"), [f"source agentic-defaults {self.source} 1.0.0"])

    def test_an_older_agd_still_reads_the_lock(self):
        # "agd's readers pick lines by their first word and skip the rest, so older agd reads the lock."
        self.assertEqual(len(self.lock_lines("commit")), 1)
        older = self.base / "older-agd"
        older.write_text(run(["git", "show", f"{OLDER_AGD}:bin/agd"], REPO).stdout)
        result = self.agd("status", agd=older)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_status_and_update_stop_with_both_commits_and_the_change(self):
        # "`status` and `update` compare it with the tag now; if it moved, say so with both commits, show the
        # change (a diff of the installed packs' files between the two commits, as `git diff` prints it), and
        # stop." Stopping is checked as writing nothing, not as an exit code: agd's plain `status` exits 0
        # even when an update is due.
        now = self.move_tag()
        before = self.files()
        for command in ("status", "update"):
            with self.subTest(command):
                result = self.agd(command)
                output = result.stdout + result.stderr
                for text in (self.was[:7], now[:7], "-Developer rules.", "+Sneaky rules."):
                    self.assertIn(text, output)
                self.assertEqual(self.files(), before)

    def test_update_to_the_version_takes_the_moved_tag_and_records_its_commit(self):
        # "`update` goes ahead only with an explicit `--to <version>` or `--to <commit>`, and then records
        # the new commit."
        now = self.move_tag()
        result = self.agd("update", "--to", "1.0.0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Sneaky rules.", self.read(self.DEV))
        self.assertEqual(self.lock_lines("commit"), [f"commit agentic-defaults {now}"])
        self.assertEqual(self.agd("status").returncode, 0)

    def test_a_lock_without_the_commit_gains_it_on_the_next_write_with_no_warning(self):
        # "A lock without the commit (older agd, or a commit install) gets it recorded on the next write, with
        # no warning."
        with_commit = self.agd("status")
        (self.project / ".agd.lock").write_text(
            "".join(line + "\n" for line in self.lock().splitlines() if not line.startswith("commit ")))
        without = self.agd("status")
        self.assertEqual((without.returncode, without.stdout, without.stderr),
                         (with_commit.returncode, with_commit.stdout, with_commit.stderr))
        result = self.agd("remove", "flask")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.lock_lines("commit"), [f"commit agentic-defaults {self.was}"])
        self.assertFalse(pathlib.Path(self.project / self.FLASK).exists())
