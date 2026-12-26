# AI usage

Tool: Claude Code (Claude Opus 5.6). Entries record what actually happened.

| Date | AI produced | How it was checked | Corrected |
|---|---|---|---|
| 25 Dec 2026 | Phase 0: Dockerfile, Compose file, check script, placeholder page | Ran both models, both conversions and the page in Docker, then again without a network | See mistakes 1 and 2 |
| 25 Dec 2026 | Phase 1: domain, ports, validation, fakes, unit tests, CI file | pytest with coverage, mypy, ruff, bandit, pip-audit, actionlint | See mistake 3 |
| 25 Dec 2026 | Phase 2: merge, split, both conversions and their tests | Unit tests with fakes; integration tests with real pypdf, pdf2docx and LibreOffice | See mistakes 4 and 5 |
| 25 Dec 2026 | Phase 3: summarizing, classifying, reading files and their tests | Unit tests with fakes; integration tests with both real models; reading real summaries | See mistakes 6 and 7 |
| 25 Dec 2026 | Phase 4: page, GPU wrapper, README, Space deployment | Unit tests; page tests over HTTP; every tab used in Chrome with the real models | See mistakes 8 and 9 |
| 25 Dec 2026 | Phase 5: Smart Split | Unit tests, including every mix of 2 to 4 pages; the real model in Chrome on an 11-page PDF | See mistakes 11 and 12 |
| 25 Dec 2026 | Phase 6: evaluation program and all sample texts | Scoring rules tested before use; results saved unedited | See mistake 13 |
| 25 Dec 2026 | Phase 6: first draft of the report and slides | Figures taken from `evaluation/results`; references opened at their source; every page viewed | Student review is still to be done |
| 25 Dec 2026 | PowerPoint files and a summary length in characters, requested by the student | Unit tests with every limit from 1 to 699; real files, models and Chrome | See mistake 14 |
| 25 Dec 2026 | New page design, requested by the student | Every tool used in Chrome, in light and dark, and the layout at phone size | An unreadable warning in dark mode was found in a screenshot and fixed |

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
8. Buttons stayed disabled after an error (bug 5).
9. While testing in Chrome, its script clicked the wrong element twice, and it first blamed a
   Gradio setting. Recording the browser's requests showed the real reason.
10. It reported the app as working offline after tests that used a special offline setting. A
    normal offline start was very slow (bug 6).
11. Its coverage setting hid whole functions, so its earlier "100%" was not the full picture
    (bug 7).
12. Its page text suggested using scans, which the app does not support.
13. It claimed that every table without borders becomes plain text in PDF to Word, after one
    example. The evaluation showed one that survived, so the wording was corrected.
14. It expected at least 70 percent of 150 characters to be used, but the text had no sentence
    short enough. Its first repair made summaries worse and slower, so it was removed and the
    test was corrected.
15. It recommended a free ZeroGPU Space without noticing that the account must be more than 30
    days old. This was found when the student tried to create the Space. See decision 19.

## Student review
To be completed by the student: which code was read, what was questioned and what was changed.
