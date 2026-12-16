# Project lessons

Updated: 2026-11-30.

Read this file at the start of every new session together with [the memory index](docs/PROJECT_DECISIONS.md#workspace-and-collaboration) and [the sprint checklist](tasks/todo.md). Record reusable lessons from user corrections here and link to the corresponding individual memory files; keep the complete correction in memory.

## Use the existing project folder

The user corrected `Class_summary_presentation` to the existing `Final_Project/` folder. Place project work and necessary subfolders in `Final_Project/`. Keep the explicitly requested workspace `memory/` and startup `AGENTS.md` in their established locations. See [the folder correction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Reuse the transcribed course sources

Read course materials from `content_mds/`; the PDFs are already transcribed. See [the source instruction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Apply the booking mode per room

Library rooms support reservations for seats within capacity; group rooms are reserved exclusively for one group per slot. Keep the two modes explicit in planning and implementation. See [the room-mode clarification](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Plan before building and track completion

Use [tasks/todo.md](tasks/todo.md) for active sprint work. Write the plan before building and mark items complete as they ship, recording the actual result and checks. Read memory, lessons, and sprint tasks at every session start. See [the workflow instruction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Treat the old app as inspiration

Build independently inside `Final_Project/`, preferably using the existing stack. Do not assume development must extend or reorganize `Final-Patricio/`; preserve it as a reference. See [the implementation direction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Make the plan testable and prioritize room discovery

Give every task a priority, an observable expected result, a verification procedure, and evidence. The core project uses fictional rooms and prioritizes availability/capacity sorting; real school-site booking belongs last as optional work. See [verification requirements](docs/PROJECT_DECISIONS.md#workspace-and-collaboration), [the discovery problem](docs/PROJECT_DECISIONS.md#workspace-and-collaboration), and [the scope clarification](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Separate planning from development

The originating planning chat produces planning and handoff documents; the explicitly designated development chat owns implementation. Disclose the code already created before this scope change. Structure future subagent work in its own document after the plans are verified. See [the chat-scope instruction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration) and [the workflow request](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Honor the assigned development scope

The separate implementation chat is authorized to execute P0–P2 with bounded specialists and independent verification. Continue useful local work while cloud access is missing, but never replace live Azure/human evidence with scripts or mark the overall goal complete. See [the development authorization](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Separate demo allowance from recurring hosting

The user clarified the proposedUSD10 limit covers the demo deployment and teardown. Price that short lifecycle and remove demo resources; a monthly Azure budget alert is a separate mechanism and cannot enforce the demo allowance. See [the correction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

## Keep requested human details as placeholders

When the user asks to proceed with placeholders, use visibly labelled draft fields for human members, actual contributions and the presentation appointment. Do not ask for the same details again during the current preparation, invent evidence, or check off human verification. See [the placeholder instruction](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).
