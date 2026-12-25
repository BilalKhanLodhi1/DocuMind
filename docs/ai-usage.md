# AI usage

Tool: Claude Code (Claude Opus 5.6). Entries record what actually happened.

| Date | AI produced | How it was checked | Corrected |
|---|---|---|---|
| 25 Dec 2026 | Phase 0: Dockerfile, Compose file, check script, placeholder page | Ran both models, both conversions and the page in Docker, then again without a network | See mistakes 1 and 2 |
| 25 Dec 2026 | Phase 1: domain, ports, validation, fakes, unit tests, CI file | pytest with coverage, mypy, ruff, bandit, pip-audit, actionlint | See mistake 3 |

## AI mistakes
1. It reported that the first image build had succeeded. The build had failed because the log
   folder was missing, and a final `echo` hid the failure. A later command built the image.
2. Its first setup allowed the duplicate model download (bug 1 in the debugging log).
3. Its first dependency audit skipped PyTorch, because the `+cpu` version is not on PyPI. CI now
   audits the plain version number as well.

## Student review
To be completed by the student: which code was read, what was questioned and what was changed.
