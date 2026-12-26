# Changelog

What changed in the kit. The next version's changes are collected here; each released version's notes, including manual steps for existing copies, are on its GitHub release, linked below. To see what an update would change in a project, run `agd status` there.

Version numbers: **major** when something is renamed or removed and existing copies need manual changes, **minor** for new agents, skills or rules, **patch** for wording and fixes. Before 1.0, a minor version may also need manual changes; its notes list them under "Manual steps". A bullet can end with issue markers: `(#12)` closes #12 when the version is released, and `(ref #20, #12)` also comments on #20 and leaves it open. Each release is a git tag (`v0.1.0`), and the first line of a project's `AGENTS.md` shows which version its copy came from.

## 0.8.0 (unreleased)

- New `django` pack, for server-rendered Django apps. Its `django-developer` agent implements models, views, forms, templates, admin pages and management commands, and owns migrations too, because a model and its migration are one edit; the architect, the relational database developer and the `relational-database` skill now say so. The `django` skill holds the practices, including how to rename a field without a terminal: `makemigrations --noinput` removes the column and adds an empty one. In an existing project, `agd status` lists the new pack and `agd add django` installs it. (#17)
- A project scan also proposes `agd add <pack>` for a framework or platform the project uses whose pack isn't installed. It still runs neither `agd add` nor `agd remove`. (ref #17)
- The project survey and the context check recognize a `tests.py` module, the file Django creates for an app's tests. Before, the survey reported no tests in such a project, and the context check asked for a `CONTEXT.md` update when only tests had changed. (ref #17)

## Released

- [0.7.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.7.0) (2026-12-08)
- [0.6.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.6.0) (2026-11-29)
- [0.5.4](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.4) (2026-11-04)
- [0.5.3](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.3) (2026-11-01)
- [0.5.2](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.2) (2026-10-28)
- [0.5.1](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.1) (2026-10-27)
- [0.5.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.0) (2026-10-27)
- [0.4.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.4.0) (2026-10-24)
- [0.3.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.3.0) (2026-10-24)
- [0.2.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.2.0) (2026-10-21)
- [0.1.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.1.0) (2026-10-11)
