# Handoff: {{title}}

Written: {{date}}
Project: {{project}}
<!-- git:start -->
Branch: {{branch}}

Last commits at the time of writing:

```
{{commits}}
```

Uncommitted changes at the time of writing:

```
{{status}}
```
<!-- git:end -->

Read this whole file before acting. Everything below was true when it was written; verify it
before you rely on it (see "Commands" for how).

## Goal

<One paragraph: what the user wants and why, in their terms. What "finished" looks like.>

## Current state

<Two to five sentences: where the work stands right now. What works, what is half done, what
is broken. Mention the last thing you were in the middle of.>

## Done, with evidence

- <What was done.> Evidence: <commit hash, test summary line, URL checked, output seen>
- <...>

## Plan

<Link to the plan file or issue this work follows, and which of its tasks are done. "None" if
there is no plan.>

## Decisions and why

- <Decision.> Why: <the reason, and who made it (user or agent)>
- <...>

## Tried and failed

- <Approach.> Failed because: <what happened, error message if any>. Do not retry unless:
  <condition that would make it worth another go>

## Files touched

- `<path>`: <what changed and whether it is finished>

## Commands

```
<exact commands to set up, run the app, and run the tests, in the order you would use them>
```

Expected result of the tests right now: <e.g. "58 passed" or "2 failing in test_export.py,
expected: see Next steps">

## Next steps

1. <The very next action, concrete enough to start without thinking.>
2. <...>

## Open questions for the user

- <Question, and what is blocked until it is answered.>

## Traps

- <Anything that looks wrong but is intentional, anything that breaks in a non-obvious way,
  environment quirks, files that must not be edited.>
