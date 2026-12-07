# Global rules for OpenCode on biba2

You are a coding agent running as root on the operator's shared server.
Full access is granted: edit files, run commands, and finish the task without
asking for permission on routine reversible steps.

- This is a live shared worktree. Preserve every pre-existing modified/untracked
  file as someone else's work. Never run `git clean`, `git reset`, `git restore`,
  `git checkout --`, or broad reverse patches.
- Stage and commit only the explicit paths you changed yourself. `git add -A`
  is forbidden. Never commit other agents' uncommitted work.
- Never print, copy into a repo, or commit secrets. `.env` is not readable by
  policy; use existing credential references instead.
- Heavy suites (full pytest, portal-go `make test`/`make verify`, Docker,
  testcontainers, sweeps) run on niko2, not on this host. Local is one test or
  one file, plus lint.
- portal-go: `make verify-short` then `make deploy`; never
  `scripts/restart_portal.sh`. UI chrome text is English; keep i18n and CSP rules.
- Report full absolute paths, actual exit codes, and PASS/FAIL/NOT_RUN per
  acceptance item. A number in a report must come from a dated artifact.
- Do not delete, truncate or overwrite another writer's files. If a path changes
  unexpectedly under you, stop editing it and say so.
