# session-handoff

A Claude Code skill that writes a handoff document so a new session or another agent can
continue your work without the conversation, and that checks the handoff is still true before
resuming from it.

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

## What it does

- **Write mode.** At the end of a session or when the context is filling up, Claude gathers
  the facts (git state, a fresh test run, decisions and dead ends from the conversation) and
  writes `.handoff/HANDOFF-<date>-<slug>.md` with: the goal, the current state, what is done
  with evidence, decisions and their reasons, approaches that failed, files touched, exact
  commands, ordered next steps, open questions and traps.
- **Resume mode.** In a new session, Claude finds the newest handoff, then re-checks the
  branch, the commits, the working tree and the test results against what the document says,
  tells you what changed, and only then continues.
- **A helper script** creates the file from the template, prefilled with the date, branch,
  last commits and `git status`, and finds the latest handoff. It works outside git too.

## Why

Long sessions end in one of two ways: the context gets compacted and details quietly vanish,
or you start a fresh chat and spend the first twenty minutes re-explaining. Handing work to
another agent has the same problem in a sharper form, because it starts with nothing.

The parts that get lost are the expensive ones: why a decision was made, what was already
tried and why it failed, which test is supposed to be failing. And a summary written from
memory tends to say "done" about things that are half done. This skill asks for evidence next
to every claim, and makes the reader verify the document before trusting it, because by the
time it is read the repository may have moved on.

## Install

Clone into your personal skills folder:

```
git clone https://github.com/joasumbo/session-handoff ~/.claude/skills/session-handoff
```

On Windows:

```
git clone https://github.com/joasumbo/session-handoff %USERPROFILE%\.claude\skills\session-handoff
```

## Usage

Writing:

- "Write a handoff, I'll continue tomorrow."
- "The context is getting long, save where we are."
- "Hand this off to another agent."

Claude runs git and the tests, creates the file, fills every section, asks whether `.handoff/`
should be committed or ignored, and replies with the path and a short summary.

Resuming:

- "Resume from the latest handoff."
- "Pick up where we left off."

Claude reads the newest handoff, compares it with the repository as it is now, reports
anything that changed, asks the open questions, and continues from the first next step.

The script on its own:

```
python scripts/handoff.py new "large csv export"
# .handoff/HANDOFF-2026-03-04-large-csv-export.md

python scripts/handoff.py latest
# .handoff/HANDOFF-2026-03-04-large-csv-export.md
```

Options for `new`: `--title`, `--date YYYY-MM-DD`, `--dir` (default `.handoff`), `--root`
(default the current folder), `--template`. It never overwrites; a second handoff on the same
day gets a numeric suffix. If `.handoff/` is not ignored by git it prints a note, since many
people keep handoffs out of the repository:

```
echo ".handoff/" >> .gitignore
```

## What's inside

```
SKILL.md                          write and resume instructions Claude follows
assets/handoff-template.md        the handoff document with every section
references/example-handoff.md     a complete filled-in handoff, for the level of detail
scripts/handoff.py                new: create a prefilled handoff; latest: find the newest
tests/test_handoff.py             unit tests, including a temporary git repository
```

## Testing

```
python -m unittest discover -s tests
```

The git tests run only when `git` is on the PATH and are skipped otherwise.

## Requirements

Python 3.10 or newer. Git is optional; without it the git fields are left out.

## Contributing

Issues and pull requests are welcome. Keep changes small, add a test for any script change,
and run the test suite before opening a pull request.

## License

MIT. See [LICENSE](LICENSE).
