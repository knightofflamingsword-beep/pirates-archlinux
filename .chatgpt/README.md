# ChatGPT project workspace

This directory contains durable working notes for ChatGPT-assisted work in this repository.

It is a continuity aid, not a second source of truth and not a dump of private internal reasoning. Record:
- verified project state and current baselines;
- accepted decisions, constraints and their practical consequences;
- completed analysis, corrections and links to source evidence;
- current next steps, dependencies and blockers.

Do **not** store hidden chain-of-thought, speculative private deliberation, credentials, personal data, local machine paths that identify a person, or generated notes that are not grounded in repository evidence.

## Files

- [PROJECT_STATE.md](PROJECT_STATE.md) — concise project snapshot and active work status.
- [DECISIONS.md](DECISIONS.md) — durable project rules and accepted technical decisions.
- [WORKLOG.md](WORKLOG.md) — dated record of meaningful completed work and corrections.
- [NEXT_STEPS.md](NEXT_STEPS.md) — current read-only queue and analytical exit gate.

## Update protocol

1. Read this directory at the start of a resumed ChatGPT project session when the repository is available.
2. Confirm the current branch, main baseline, relevant PR head and source-file hashes before relying on old notes.
3. Update these notes in the same existing documentation PR as related project knowledge whenever practical; do not create duplicate PRs for the same workstream.
4. Keep detailed, reviewable technical reports in \`docs/\`. Link to them here rather than copying long reports.
5. Mark a fact as accepted only after it has been checked against the relevant source baseline and the project owner has accepted it.
6. Distinguish implemented, analytically accepted, proposed and pending work. Never label a proposed test as implemented.
7. Do not authorize implementation merely because an audit or roadmap entry is complete. The project owner must explicitly close the overall analysis phase and approve implementation.

These files are ordinary tracked Markdown. They do not synchronize automatically with ChatGPT memory or load themselves into a new conversation; they must be read from the repository when the project is resumed.
