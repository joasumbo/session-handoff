---
name: session-handoff
description: Write a handoff document that lets a fresh session or another agent continue the work without the conversation, and resume from one safely. Write mode captures the goal, current state, what is done with evidence (commits, test results), decisions and their reasons, dead ends, files touched, exact commands, ordered next steps, open questions and traps, in .handoff/HANDOFF-<date>-<slug>.md. Resume mode reads the newest handoff and re-verifies its claims (git state, tests) before acting, since it may be stale. Use when the user says "write a handoff", "hand this off", "summarize the session so I can continue later", "the context is getting long", "save progress for a new chat", "pass this to another agent", "pick up where we left off", "continue from the handoff", "resume from the handoff", "before I clear the chat", or at the end of a long working session.
---

# Session handoff

A conversation is a poor place to keep the state of a piece of work: it gets compacted, it
ends, and nobody else can read it. A handoff document moves that state into a file that a new
session, another agent or a colleague can act on cold. This skill has two modes.

- **Write**: at the end of a session, when the context is getting long, before a risky step,
  or when the user asks to pass the work on.
- **Resume**: at the start of a session, when the user says to continue or points at a
  handoff, or when `.handoff/` exists and the user asks what was going on.

Paths written as `<skill-dir>/...` point into this skill's own folder: the base directory
Claude Code shows when the skill loads (usually `~/.claude/skills/session-handoff`). Run the scripts
from the project root with that full path; the project does not contain them.

## Write mode

### 1. Gather facts before writing

Writing from memory produces confident fiction. Collect the evidence first:

- `git status`, `git log --oneline -10`, and `git diff --stat` for uncommitted work.
- Run the test suite now and keep the summary line. If it takes too long, run the relevant
  part and say which part.
- Look back over the conversation for decisions the user made, approaches that failed and
  questions still unanswered. These live only in the conversation and are the first thing
  lost.

### 2. Create the file

```
python <skill-dir>/scripts/handoff.py new "<a few words naming the work>"
```

This creates `.handoff/HANDOFF-<YYYY-MM-DD>-<slug>.md` from `<skill-dir>/assets/handoff-template.md`,
prefilled with the date, the project folder name and, inside a git repository, the branch,
the last five commits and `git status --short`. Outside git those fields are left out. It
never overwrites: a second handoff on the same day gets a `-2` suffix. Options: `--title`,
`--dir` for another folder, `--root` for another project, `--date`.

If the script prints a note that `.handoff/` is not ignored by git, ask the user whether
handoffs should be committed. Some teams want them in the repository as a work log; others
want them private. If private, add `.handoff/` to `.gitignore`.

If Python is not available, copy the template by hand to the same path and fill the git
fields from the commands above.

### 3. Fill every section

Write for a reader who is capable but has seen none of the conversation. The rules below come
from what goes wrong when a handoff is read cold:

- **Goal**: the user's intent in their terms, plus what finished looks like. Without it, the
  next agent optimises the wrong thing.
- **Current state**: honest and specific. "Export works for small files; large files time out
  at about 30 s; I was in the middle of moving the write to a background job." Half-done work
  described as done is the most expensive mistake a handoff can make.
- **Done, with evidence**: each claim pairs with something checkable: a commit hash, a test
  summary line, an output you saw. A claim without evidence is marked "not verified".
- **Plan**: if the work follows a plan file or an issue, link it and say which of its tasks
  are done. The next agent should continue the plan, not rebuild it.
- **Decisions and why**: include who decided. A decision the user made is a constraint; one
  you made is a default the next agent may revisit with good reason.
- **Tried and failed**: the approach, the actual error, and the condition under which it would
  be worth retrying. This is what saves the next session from repeating your afternoon.
- **Files touched**: path, what changed, finished or not.
- **Commands**: the exact commands to set up, run and test, copy-pasteable, in order, and the
  test result to expect right now (including known failures).
- **Next steps**: ordered, the first one concrete enough to start without thinking.
- **Open questions**: what only the user can answer, and what each one blocks.
- **Traps**: things that look wrong but are intentional, environment quirks, files not to
  edit, flaky tests.

Keep it to what the next reader needs. Paste error messages and command output exactly, but
leave out the story of how you got there unless the path itself matters.

Never put secrets in a handoff: no tokens, passwords or keys. Write where they live (an
environment variable name, a secrets manager entry) instead, because handoffs get committed,
pasted and shared.

### 4. Finish

Re-read the file once as the next agent would. Then tell the user the path and give a two or
three line summary. If they will start a new session, suggest the opening prompt: "Resume from
the latest handoff in .handoff/."

## Resume mode

The handoff describes the world at the moment it was written. Since then someone may have
committed, switched branches, merged or fixed the thing marked broken. Acting on a stale
handoff is worse than having none, so verify before you act.

1. **Find it.** `python <skill-dir>/scripts/handoff.py latest` prints the newest handoff (by the date in
   the name, then modification time). If the user named a file, use that one. Read all of it.
2. **Re-verify the claims, then report differences:**
   - `git branch --show-current` against the recorded branch.
   - `git log --oneline -10`: are the recorded commits there? Are there newer ones?
   - `git status --short` against the recorded uncommitted changes.
   - Run the test command from the handoff and compare with the expected result.
   - Spot-check one or two "done" claims by reading the code they point at.
3. **Tell the user what you found** in a few lines: what still holds, what changed, and what
   you will do first. If something important differs (different branch, tests now failing
   that were passing, the next step already done), ask before continuing rather than pressing
   on with the old plan.
4. **Respect the record.** Do not retry anything under "Tried and failed" unless its retry
   condition is now met. Treat decisions marked as the user's as fixed. Ask the open questions
   if they still block the next step.
5. **Keep it current.** When you finish a session that started from a handoff, write a new
   one rather than editing the old; the trail of handoffs is a useful history.

## Example

The user says: "We're at 80% context, write a handoff so I can continue tomorrow."

1. Run `git status` (two modified files), `git log --oneline -5`, and `pytest -q`
   (`47 passed, 1 failed`, the failure is the timeout test you were working on).
2. `python <skill-dir>/scripts/handoff.py new "large csv export"` creates
   `.handoff/HANDOFF-2026-03-04-large-csv-export.md`; the script notes `.handoff/` is not
   ignored, so ask the user, who wants it private; add it to `.gitignore`.
3. Fill it: goal (export of up to 1M orders without timeouts), state (streaming writer done
   and committed at `4f2a91c`, background job half written in `jobs/export.py`), failed
   attempt (raising the proxy timeout: hosting limit is fixed at 60 s), next step (finish
   `ExportJob.run`, make `test_export_large_file` pass), open question (email the file or show
   a download link?).
4. Reply with the path and a three line summary.

Next day, new session: "Resume from the latest handoff."

1. `handoff.py latest` gives the file. Read it.
2. Branch matches; `git log` shows one new commit, "Fix typo in README", by the user;
   `pytest -q` gives the same 1 failure. State holds.
3. Tell the user: "Handoff still valid, one new README commit. Open question first: email or
   download link?" Then continue from step 1 of Next steps.

A complete filled-in handoff is in `references/example-handoff.md`; read it when you want to
see the expected level of detail.
