# Changelog

What changed in the kit. The next version's changes are collected here; each released version's notes, including manual steps for existing copies, are on its GitHub release, linked below. To see what an update would change in a project, run `agd status` there.

Version numbers: **major** when something is renamed or removed and existing copies need manual changes, **minor** for new agents, skills or rules, **patch** for wording and fixes. Before 1.0, a minor version may also need manual changes; its notes list them under "Manual steps". A bullet can end with issue markers: `(#12)` closes #12 when the version is released, and `(ref #20, #12)` also comments on #20 and leaves it open. Each release is a git tag (`v0.1.0`), and the first line of a project's `AGENTS.md` shows which version its copy came from.

## 0.6.0 (unreleased)

- New skills `review-change`, `plan-task` and `run-plan`, in the core pack: commands you type (`/review-change`, `/plan-task`, `/run-plan` in Claude Code) that hand the work to the kit's agents. In the kit's eval, agents never started unless the user asked for them, from either the working agreement or a routing table; with these commands they started in all 6 runs, at 1.1 to 3.1 times the cost. (#14)

## Released

- [0.5.4](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.4) (2026-11-04)
- [0.5.3](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.3) (2026-11-01)
- [0.5.2](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.2) (2026-10-28)
- [0.5.1](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.1) (2026-10-27)
- [0.5.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.5.0) (2026-10-27)
- [0.4.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.4.0) (2026-10-24)
- [0.3.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.3.0) (2026-10-24)
- [0.2.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.2.0) (2026-10-21)
- [0.1.0](https://github.com/Zejnilovic/agentic-defaults/releases/tag/v0.1.0) (2026-10-11)
