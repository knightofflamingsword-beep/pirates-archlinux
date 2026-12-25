# ChatGPT project workspace

This directory is the durable working notebook for ChatGPT-assisted work in this repository. It keeps project continuity in tracked Markdown without duplicating the complete technical reports or storing private internal reasoning.

## Start here when resuming work

1. Read [PROJECT_STATE.md](PROJECT_STATE.md) for the current baseline, active PR and phase.
2. Read [DECISIONS.md](DECISIONS.md) for constraints and accepted decisions.
3. Read [audits/INDEX.md](audits/INDEX.md) for the complete audit register, canonical reports and accepted/pending status.
4. Read [WORKLOG.md](WORKLOG.md) for accepted milestones and [SESSION_LOG.md](SESSION_LOG.md) for meaningful session outcomes.
5. Read [NEXT_STEPS.md](NEXT_STEPS.md) for the current queue.
6. Verify the actual main SHA, active PR head, relevant source blobs and CI status before relying on any recorded baseline.

## Files and directories

- [PROJECT_STATE.md](PROJECT_STATE.md) — concise project snapshot and active status.
- [DECISIONS.md](DECISIONS.md) — durable workflow and technical decisions.
- [WORKLOG.md](WORKLOG.md) — accepted project milestones.
- [SESSION_LOG.md](SESSION_LOG.md) — dated record of meaningful project-session outcomes; not a chat transcript.
- [NEXT_STEPS.md](NEXT_STEPS.md) — current read-only queue and analytical exit gate.
- [audits/INDEX.md](audits/INDEX.md) — central register of all known project audits, their baselines, statuses and canonical report locations.
- [audits/AUDIT_TEMPLATE.md](audits/AUDIT_TEMPLATE.md) — template for future audit records.
- [audits/](audits/) — central audit index, compact digests for the complete audit corpus, and session-derived audit notes. Start from audits/INDEX.md; its Quick audit digests section links to the thematic summaries.

## Where detailed reports live

Existing full technical reports remain under [../docs/](../docs/). The audit register links to each canonical report. This avoids maintaining two diverging copies of long source analyses. When a detailed report is deliberately moved, update every link and record the path migration in the same PR.

## Update protocol — required for future work

1. **At session start:** read this workspace; verify branch, main baseline, relevant PR head, source blobs and current CI before acting.
2. **After every meaningful audit:** update the detailed canonical report, register it in audits/INDEX.md, and append the accepted/pending result to WORKLOG.md or SESSION_LOG.md in the same existing documentation PR where practical.
3. **After every correction:** update the active conclusion, explicitly note the retracted statement and its replacement, and keep the evidence for the correction. Never leave a known false claim in the current summary.
4. **Track evidence quality:** identify source facts, static reachability, executed runtime tests, inferred behavior and open hypotheses separately.
5. **Keep statuses precise:** accepted analytical audit is not implementation; proposed test is not implemented; a merged consumer package does not close unrelated consumers.
6. **Preserve history without transcripts:** record decisions, factual findings, corrections, commands/results when useful, baselines, limitations and links. Do not record hidden chain-of-thought, speculation as fact, credentials, personal data or irrelevant chat.
7. **One source of truth:** detailed reports remain in docs/; this workspace is the index, compact state ledger and continuity log. Do not create duplicate PRs for related updates.
8. **Implementation gate:** no implementation tasks, code edits or implementation PRs until the overall analytical phase has been reviewed and the project owner explicitly authorizes the transition.

These files are ordinary tracked Markdown. They do not synchronize automatically with ChatGPT memory or load themselves into a new conversation; they must be read from the repository when a project session resumes.
