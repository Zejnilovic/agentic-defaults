---
name: cli-ux
description: Practices for command-line interfaces - commands, arguments and flags, help, output for people and for scripts, errors and exit codes, color and terminals, prompts and confirmations, configuration and compatibility. Use when adding or changing a CLI command, flag, output or message, or reviewing such changes.
---

<!-- From agentic-defaults. Kit updates replace this file except a "## This project" section at the end, which belongs to the project. Edit nothing else. Rules for all work go in AGENTS.md "This project". -->

# Command-line interfaces

Follow the project first. Read the CLI's `CONTEXT.md`, run its `--help`, find the closest existing command, and reuse its argument parser, names, flags, output format and error format. The project's conventions win over this list, most of which comes from the [Command Line Interface Guidelines](https://clig.dev).

Every command has two users: a person at a terminal and a script. Serve both.

## Commands, arguments and flags

- Parse arguments with the project's parser, or the language's usual library. Parse by hand only where there is none, as in plain shell scripts.
- Prefer flags to positional arguments. Several arguments of the same kind, such as file names, are fine; two different kinds call for flags.
- Every flag has a long form (`--force`). Give one-letter forms only to frequently used flags.
- Use the common names where they fit: `-h, --help`, `--version`, `-q, --quiet`, `-f, --force`, `-n, --dry-run`, `-o, --output`, `-a, --all`, `--json`, `--no-input`. Avoid `-v`, which means verbose in some tools and version in others.
- A flag means the same thing in every command, and similar commands are named and shaped alike. Don't add commands whose names are easy to confuse, such as `update` and `upgrade`.
- Make the default right for most users. A flag is for the exception.
- When a command reads or writes a file, accept `-` for stdin or stdout.
- Never take a secret as a flag value: it leaks into the process list and shell history. Read it from a file (`--token-file`) or stdin.
- Validate all input first, and fail before anything has changed.

## Help

- `-h` and `--help` show help on every command, whatever other arguments are given.
- A command run without an argument it needs prints a one-line description, one or two examples and how to get the full help, and exits non-zero.
- Full help: what the command does in one line, the usage line, the most common examples first, then the flags with their defaults.
- When input looks like a typo of a command or flag, suggest the right one ("Did you mean `status`?"). Don't run it without asking.

## Output

- The command's result goes to stdout: the data asked for, or what was done. Errors, warnings, progress and logs go to stderr, so a pipe gets only the result.
- Output is for people by default. When scripts may use the data, add `--json` and keep its fields stable.
- On success, say briefly what happened, above all what changed. Suggest the next command when there is an obvious one. `-q` hides everything that isn't essential.
- Use color only for meaning, and never as the only signal: the words must say it too. Print no color when the stream isn't a terminal, `NO_COLOR` is set and not empty, `TERM` is `dumb`, or `--no-color` is given.
- Show no spinner or progress bar when stdout isn't a terminal.
- Print something within 100 ms. Say what you're doing before a network call, and show progress for anything that can take longer than about a second.
- No debug output, log levels or internal names unless `--verbose` or `--debug` is given.

## Errors and exit codes

- Exit 0 on success and non-zero on any failure, including partial failure. Keep existing exit codes. Add a distinct one only for a failure scripts must tell apart, and list it in the help.
- Catch expected errors and rewrite them for people: what went wrong, in their words, and what to do. "Can't write report.csv: permission denied. Choose another file with --output."
- Put the most important line last, where the eye lands. Group many similar errors under one line.
- On an unexpected error, say so briefly, where the details are (for example a log file or `--debug`), and how to report the bug.

## Prompts and dangerous actions

- Prompt only when stdin is a terminal, and never require a prompt: every prompt has a flag that answers it. Without a terminal, or with `--no-input`, fail with a message that names the flag.
- Before a change that is hard to undo, such as deleting a directory or a remote resource, ask for confirmation, offer `--dry-run`, and let `--force` skip the question in scripts. For a severe one, such as deleting a whole server or app, ask the user to type its name, with `--confirm=<name>` for scripts. An explicit `delete` of one local file may go without asking.
- Don't show a password as it is typed.
- Ctrl-C stops quickly: say so at once, and put a time limit on clean-up.
- Network calls have a timeout with a sensible default.

## Configuration

- Precedence, highest first: flags, environment variables, project config, user config, system config.
- User config goes under `$XDG_CONFIG_HOME`, or `~/.config` when it isn't set, unless the project already uses another place.
- Ask before changing configuration that isn't the tool's own, such as a shell profile, and say exactly what changes.

## Compatibility (production)

- Commands, flags, exit codes and `--json` output are an interface that scripts depend on. Change them by adding, and keep old forms working.
- When a change can't be additive, first warn in the tool whenever the old form is used, say how to switch, and note it in the changelog.
- Output for people may change; point scripts to `--json`.
- No catch-all default command, and no automatic abbreviations of commands: both can turn a new command into a breaking change. Aliases are explicit and stay.

## Tests

- Test through the entry point: arguments in; stdout, stderr and exit code out. Use the parser's test runner if it has one, for example Click's `CliRunner`.
- Cover the help, every error a user can hit, the exit codes, and the `--json` fields.
- Test without a terminal: redirected output has no color codes or progress, and missing input fails with the flag to pass instead of waiting for a prompt.

## Stop and report before

- removing or renaming a command or flag, or changing an exit code or a `--json` field,
- adding a library for parsing, prompts, color or progress,
- changing how secrets or credentials are read,
- a command that changes data or live systems with no confirmation and no `--dry-run`.
