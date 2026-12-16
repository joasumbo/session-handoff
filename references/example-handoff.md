# Handoff: large csv export

Written: 2026-03-04
Project: shop-api
Branch: feature/large-export

Last commits at the time of writing:

```
4f2a91c 2026-03-04 Stream CSV rows instead of building the file in memory
b81e07d 2026-03-03 Add export endpoint behind the orders.export permission
9c3d5aa 2026-03-03 Add failing test for exports over 100k rows
```

Uncommitted changes at the time of writing:

```
 M jobs/export.py
 M tests/test_export.py
```

Read this whole file before acting. Everything below was true when it was written; verify it
before you rely on it (see "Commands" for how).

## Goal

Store managers need to export all orders for a date range to CSV, up to about one million
rows, without the request timing out. Finished means: the export button starts a background
job, the user gets the file when it is ready, and `test_export_large_file` passes.

## Current state

Small exports (under 100k rows) work through the endpoint and are committed. The CSV writer
now streams rows, which fixed memory use but not the timeout: anything over roughly 300k rows
still hits the 60 s proxy limit. I was halfway through moving the export into a background job
in `jobs/export.py`; the job class exists, `run` is not finished.

## Done, with evidence

- Export endpoint with permission check. Evidence: commit `b81e07d`,
  `tests/test_export.py::test_requires_permission` passes.
- Streaming CSV writer, memory flat at about 40 MB for 500k rows. Evidence: commit `4f2a91c`,
  measured with `python -m scripts.profile_export --rows 500000`.
- Leading zeros in order numbers preserved. Evidence: `test_keeps_leading_zeros` passes.

## Decisions and why

- Background job instead of a longer timeout. Why: the hosting proxy caps requests at 60 s
  and it cannot be raised (user confirmed with the hosting provider).
- Reuse the existing job queue (`jobs/queue.py`) rather than adding a new library. Why: user
  does not want a new service to run in production.
- Semicolon as separator. Why: the user's spreadsheet locale expects it; decided by the user.

## Tried and failed

- Raising `PROXY_TIMEOUT` in `deploy/proxy.conf`. Failed because: the hosting platform
  overrides it; requests still cut at 60 s with `504 Gateway Timeout`. Do not retry unless:
  the project moves to different hosting.
- Building the file with pandas. Failed because: 1.8 GB memory for 1M rows, container killed
  (`exit code 137`). Do not retry.

## Files touched

- `api/orders/export.py`: endpoint and streaming writer, finished.
- `jobs/export.py`: `ExportJob` class, `run` half written, not finished.
- `tests/test_export.py`: large-file test added, currently failing as expected.

## Commands

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/pytest -q
.venv/bin/python -m jobs.worker   # needed for the background job tests
```

Expected result of the tests right now: `47 passed, 1 failed`; the failure is
`test_export_large_file`, which is the next step.

## Next steps

1. Finish `ExportJob.run` in `jobs/export.py`: write to a temp file with the streaming writer,
   then move it to `EXPORT_DIR`.
2. Make `test_export_large_file` pass.
3. Change the endpoint to enqueue the job and return 202 with a job id.
4. Notify the user when the file is ready (depends on the open question below).

## Open questions for the user

- Should the finished export be emailed or shown as a download link in the app? Blocks step 4.

## Traps

- `tests/conftest.py` sets `EXPORT_DIR` to a temp folder; running the worker by hand writes to
  the real `exports/` folder instead.
- `test_export_large_file` takes about 40 s; it is marked `slow`, so `pytest -q -m "not slow"`
  skips it when you want a fast run.
- The database credentials come from `DATABASE_URL` in the shell environment, not from a file.
