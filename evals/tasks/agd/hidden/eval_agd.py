"""Helpers for the eval's hidden behavior tests of agd, copied into the project as tests/eval_agd.py.

A temporary source repository, project and cache, with no network, as agd's own tests build them. The
hidden tests check what an issue says, not its wording, so they work with any implementation of it.
"""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
AGD = REPO / "bin/agd"
BASH = "/bin/bash" if sys.platform == "darwin" else "bash"

GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def run(args, cwd, env=None):
    return subprocess.run(args, cwd=cwd, env=env or GIT_ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True)


def write(root, rel, text="x\n"):
    path = pathlib.Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class Case(unittest.TestCase):
    DEV = ".claude/agents/developer.md"
    FLASK = ".claude/agents/flask-developer.md"
    TEAM = ".claude/agents/team-reviewer.md"
    PACKS = ("min-agd 0.1.0\n\npack core\n  AGENTS.md\n  CLAUDE.md\n  .claude/agents/developer.md\n"
             "  .claude/skills/implementation/\n\npack flask requires core\n  .claude/agents/flask-developer.md\n"
             "  .claude/skills/flask/\n\npack react requires core\n  .claude/agents/react-developer.md\n"
             "  .claude/skills/react/\n")
    KIT = {
        "AGENTS.md": "<!-- agentic-defaults {v}. From agentic-defaults down to \"This project\". -->\n\n"
                     "# Working agreement\n\n- Rule one.\n\n## This project\n\n- `make test`: ...\n",
        "CLAUDE.md": "@AGENTS.md\n",
        ".claude/agents/developer.md": "---\nname: developer\ndescription: Builds things.\nmodel: haiku\n"
                                       "skills:\n  - implementation\n---\n\nDeveloper rules.\n",
        ".claude/skills/implementation/SKILL.md": "---\nname: implementation\ndescription: How to build.\n---\n\nBuild.\n",
        ".claude/agents/flask-developer.md": "---\nname: flask-developer\ndescription: Flask.\nmodel: haiku\n---\n\nFlask.\n",
        ".claude/skills/flask/SKILL.md": "---\nname: flask\ndescription: Flask practices.\n---\n\nFlask.\n",
        ".claude/agents/react-developer.md": "---\nname: react-developer\ndescription: React.\nmodel: haiku\n---\n\nReact.\n",
        ".claude/skills/react/SKILL.md": "---\nname: react\ndescription: React practices.\n---\n\nReact.\n",
    }

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self._tmp.name)
        self.source, self.project, self.cache = self.base / "source", self.base / "project", self.base / "cache"
        self.source.mkdir()
        self.project.mkdir()
        run(["git", "init", "-q", "-b", "main"], self.source)
        self.env = {**GIT_ENV, "AGD_SOURCE": str(self.source), "AGD_CACHE": str(self.cache)}

    def tearDown(self):
        self._tmp.cleanup()

    def release(self, version, changes=None, packs=None):
        """Commits KIT with changes (None deletes a file) to the source and tags it v<version>."""
        for rel, text in {**self.KIT, **(changes or {})}.items():
            if text is None:
                (self.source / "kit" / rel).unlink()
            else:
                write(self.source, f"kit/{rel}", text.replace("{v}", version))
        write(self.source, "packs.txt", packs or self.PACKS)
        write(self.source, "VERSION", version + "\n")
        run(["git", "add", "-A"], self.source)
        self.assertEqual(run(["git", "commit", "-q", "-m", version], self.source).returncode, 0)
        run(["git", "tag", f"v{version}"], self.source)

    def team(self):
        """A second source, keeping its kit at its root, with one pack that requires the first one's core."""
        repo = self.base / "team"
        repo.mkdir()
        run(["git", "init", "-q", "-b", "main"], repo)
        write(repo, self.TEAM, "---\nname: team-reviewer\ndescription: Ours.\n---\n\nReview.\n")
        write(repo, "packs.txt", f"root .\n\npack review requires agentic-defaults:core\n  {self.TEAM}\n")
        run(["git", "add", "-A"], repo)
        run(["git", "commit", "-q", "-m", "1.0.0"], repo)
        run(["git", "tag", "v1.0.0"], repo)
        return repo

    def agd(self, *args, agd=None):
        return subprocess.run([BASH, str(agd or AGD), "-C", str(self.project), *args], env=self.env,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True)

    def init(self, *args):
        result = self.agd("init", *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def read(self, rel):
        return (self.project / rel).read_text()

    def lock(self):
        return (self.project / ".agd.lock").read_text()

    def lock_lines(self, kind):
        return [line for line in self.lock().splitlines() if line.startswith(kind + " ")]

    def files(self, root=None):
        """Every file under root (the project by default) and its text."""
        root = pathlib.Path(root or self.project)
        return {str(p.relative_to(root)): p.read_text(errors="replace")
                for p in sorted(root.rglob("*")) if p.is_file() and ".git" not in p.relative_to(root).parts}
