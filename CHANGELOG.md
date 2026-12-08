# Changelog

What changed in the kit. The next version's changes are collected here; each released version's notes, including manual steps for existing copies, are on its GitHub release, linked below. To see what an update would change in a project, run `agd status` there.

Version numbers: **major** when something is renamed or removed and existing copies need manual changes, **minor** for new agents, skills or rules, **patch** for wording and fixes. Before 1.0, a minor version may also need manual changes; its notes list them under "Manual steps". A bullet can end with issue markers: `(#12)` closes #12 when the version is released, and `(ref #20, #12)` also comments on #20 and leaves it open. Each release is a git tag (`v0.1.0`), and the first line of a project's `AGENTS.md` shows which version its copy came from.

## 0.7.0 (unreleased)

- New `ux` pack, for projects with web pages or a command-line interface. Its `ux-designer` agent designs how people use a new page, form, flow or command (the flow, each state and the exact wording, with Musts that tests can check) before the architect plans it, and reviews changes users see or type, running a changed CLI's help and errors without a terminal, as a script would. Its two skills hold the practices: `web-ux` for flows, states, forms, error messages, destructive actions and accessibility to WCAG 2.2 AA, and `cli-ux` for flags, help, output for people and for scripts, exit codes, color, prompts and compatibility, mostly from the Command Line Interface Guidelines (clig.dev). In an existing project, `agd status` lists the new pack and `agd add ux` installs it.
- `/plan-task` starts the UX designer before the architect when a change adds or changes a page, form, flow or command, and `/review-change` adds a UX review when a change alters what users see or type. Plans get an optional `## User experience` section, which the architect builds the steps from and developers follow through the `implementation` skill, together with `web-ux` or `cli-ux`. The reviewer recommends a UX review for such changes, and a project scan proposes removing the `ux` pack where there are neither web pages nor a command-line interface.

## Released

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
