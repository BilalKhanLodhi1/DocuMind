# AI usage

Tool: Claude Code (Claude Opus 5.6). Entries record what actually happened.

| Date | AI produced | How it was checked | Corrected |
|---|---|---|---|
| 25 Dec 2026 | Phase 0: Dockerfile, Compose file, check script, placeholder page | Ran both models, both conversions and the page in Docker, then again without a network | See mistakes 1 and 2 |
| 25 Dec 2026 | Phase 1: domain, ports, validation, fakes, unit tests, CI file | pytest with coverage, mypy, ruff, bandit, pip-audit, actionlint | See mistake 3 |
| 25 Dec 2026 | Phase 2: merge, split, both conversions and their tests | Unit tests with fakes; integration tests with real pypdf, pdf2docx and LibreOffice | See mistakes 4 and 5 |
| 25 Dec 2026 | Phase 3: summarizing, classifying, reading files and their tests | Unit tests with fakes; integration tests with both real models; reading real summaries | See mistakes 6 and 7 |

## AI mistakes
1. It reported that the first image build had succeeded. The build had failed because the log
   folder was missing, and a final `echo` hid the failure. A later command built the image.
2. Its first setup allowed the duplicate model download (bug 1 in the debugging log).
3. Its first dependency audit skipped PyTorch, because the `+cpu` version is not on PyPI. CI now
   audits the plain version number as well.
4. It reported password-protected PDFs as damaged (bug 2 in the debugging log).
5. Its first test for remote links in Word files could not fail, so it proved nothing. A control
   test now shows that a request would be noticed.
6. Its summaries could stop in the middle of a sentence (bug 3). The tests passed; reading the
   real output found it.
7. Its "Detailed" option made no difference on short texts (bug 4).

## Student review
To be completed by the student: which code was read, what was questioned and what was changed.
