---
description: How a task moves through the Zejnilovic's agentic defaults roles, and how the kit keeps model costs down.
---

# How work flows

## Once per project

Have the analyst scan it:

> Use the analyst to scan this project.

That produces the root `CONTEXT.md` (purpose, stack, structure, contracts, a diagram) and the [standard commands](project.md#standard-commands) in `AGENTS.md`. Every later task starts from there.

## Per task

Small changes need none of this: the working agreement and skills cover a normal chat. For bigger ones, give the ticket number or put your notes in `.local_context/<task>/`, and go through the roles, skipping any the task doesn't need.

Three commands hand this flow to the agents: `/plan-task` with the ticket or notes (the `task-plans` skill, the UX designer when users will see or type something new, and the architect; it stops for your review), `/run-plan` with the plan's path (the agent each step names, then the reviewer) and `/review-change` (the reviewer, plus the security reviewer and the UX designer when the change calls for them). Use them or name the role, because Claude Code rarely starts an agent you didn't ask for: in the kit's eval, the main conversation did the work itself in every run without one. The commands were tested in Claude Code only.

```mermaid
flowchart TD
  ticket["Ticket"] -->|"fetched"| analyst
  notes[".local_context/csv-export/"] --> analyst
  analyst -->|"Goal, Requirements"| plan[".local_context/csv-export/plan.md"]
  plan --> architect
  architect -->|"contract first, Steps"| plan
  plan --> developer
  developer -->|"ticks steps, blockers"| plan
  developer --> tester --> reviewer --> documenter
  documenter -->|"facts, decisions"| ctx["CONTEXT.md, ADRs"]
  documenter -.->|"outcome, if approved"| ticket
```

1. **Analyst** fetches the ticket, reads your notes and the code, and writes the plan's Goal, Context, Requirements and Open questions.
2. **Researcher**, only when the design depends on outside facts such as a library choice or an API. The **research collector** can gather the sources first, on an everyday model.
3. **UX designer**, only when users will see or type something new, such as a page, a form or a command. It writes the flow, each state and the exact wording into the plan, with Musts that tests can check.
4. **Architect** answers the open questions, designs the approach and writes the Steps. When the work crosses a boundary, step 1 changes only the contract.
5. **Developers** implement one or a few steps at a time, each finished with the context check. Each step names its agent, in the order contract, database, backend, frontend.
6. **Tester** fills the gaps in coverage.
7. **Reviewer** checks the result against the plan. Add the **security reviewer** when the change touches authentication, permissions, untrusted input, secrets, cryptography or dependencies, and the **UX designer** when it changes what users see or type; the reviewer tells you when.
8. **Documenter** moves what lasts into `CONTEXT.md` and decision records, drafts an outcome for the ticket, and deletes the plan.

!!! example "What you type for a step"
    > relational-database-developer: implement step 2 of `.local_context/csv-export/plan.md`.

**When a step hits a wall**, the developer records it as a blocker in the plan and stops. The architect or you decide how to continue.

**To hand a task to someone else** mid-way, ask the documenter to draft a ticket update from the plan.

## Keeping model costs down

<div class="grid cards" markdown>

-   **Cheap models read, strong models think**

    ---

    The analyst and the research collector digest notes, code and sources on an everyday model; the architect and the researcher read only their short summaries.

-   **Orchestration is cheap**

    ---

    The main conversation only routes steps to agents and collects their reports, so it can run on an everyday model.

-   **Think once, execute many times**

    ---

    The architect writes steps concrete enough for an everyday model to carry out one at a time.

-   **The plan file is the handoff**

    ---

    Agents get a path and step numbers instead of a pasted plan, and a fresh session picks up where the last one stopped.

-   **Short output**

    ---

    Agents report the result first, one line per item, so their reports don't bloat the conversation that reads them.

-   **Scripts do the mechanical part**

    ---

    The survey script does most of a project scan in one command, instead of dozens of searches.

</div>

Prompts throughout the kit are written for everyday models: numbered steps, an explicit output format, and clear points where the agent stops and reports instead of trying again.
