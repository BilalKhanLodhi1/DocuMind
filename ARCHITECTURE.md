# DocuMind: AI Document Workspace
Architecture and build specification for Claude Code.
Course: SE321 Software Construction and Development, CCP Area 2. Due 29-12-2026.

## 0. Instructions for Claude Code
Read this whole file before writing code, then:
1. Work through the phases in section 13 **one at a time**. Stop after each phase, show the test output, explain the code in simple terms, and wait for approval.
2. Build only what is listed. Anything in "Out of scope" needs the student's approval.
3. Write tests in the same phase as the code. Never weaken or delete a test just to make it pass.
4. Do not commit or push without being asked. Suggest a commit message at the end of each phase. Never invent or backdate history.
5. Record real decisions, bugs and AI mistakes in `docs/` as they happen (section 12). Never fabricate results, screenshots or metrics.
6. If a library or model behaves differently from this document, say so and propose a change. Do not hide it with a workaround.

## 1. Problem and objectives
Students use separate websites to convert, split, merge and summarize documents, often uploading private files to unknown services. DocuMind does these jobs in one app and uses AI to understand the document.

Objectives:
- Apply two Hugging Face techniques: **summarization** and **zero-shot classification**.
- Provide Word to PDF, PDF to Word, merge and split.
- Keep logic independent of the UI, specified by contracts, and tested.
- Measure the results and report limitations honestly.

## 2. Features
| ID | Feature | Uses AI | Priority |
|---|---|---|---|
| F1 | Summarize pasted text, PDF, DOCX or PPTX (short / medium / detailed, or a maximum number of characters) | Yes | Must |
| F2 | Classify a document: assignment, research paper, report, resume, invoice, legal, letter; with confidence | Yes | Must |
| F3 | Merge PDFs in a chosen order | No | Must |
| F4 | Split a PDF by ranges such as `1-3,5,8-10` | No | Must |
| F5 | Word (.docx) or PowerPoint (.pptx) to PDF | No | Must |
| F6 | PDF to Word | No | Must |
| F7 | **Smart Split**: classify each page, group neighbouring pages of the same type, suggest ranges, let the user edit them, then split | Yes | Should (signature feature) |
| F8 | **Summary check**: list numbers in the summary that do not appear in the source | No | Should |

Smart Split connects the AI to the PDF tools, so the project is one system rather than a set of unrelated utilities.

**Out of scope:** login, database, OCR, chat, editing PDFs, password removal, `.doc` and `.ppt` files, languages other than English.

## 3. Technology decisions
| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.12 | Supported by the ML libraries |
| UI | Gradio 6 | Built for ML apps; little UI code; runs in the local browser |
| Summarization | `sshleifer/distilbart-cnn-12-6` | Distilled model, purpose-built for summarization |
| Classification | `MoritzLaurer/deberta-v3-base-zeroshot-v2.0` | Custom labels without training |
| Language check | `langdetect` with a fixed seed | Light; avoids another 1.1 GB model |
| Read / split / merge | `pypdf` | Pure Python, BSD licence |
| PDF to Word | `pdf2docx` | Produces editable DOCX |
| Read DOCX | `python-docx` | Standard library for the format |
| Read PPTX | `python-pptx` | Same design as `python-docx`; MIT licence |
| Word to PDF | LibreOffice headless | Good fidelity and works on Linux |
| Quality | pytest, pytest-cov, ruff, mypy, bandit, pip-audit | Testing, style, types, security |
| Running | Docker Compose for development and the demo; a Hugging Face Space later (changed 26-12-2026) | One command to start locally; see constraint 3 for the Space |
| CI/CD | GitHub Actions: checks, then Docker image build | Every push is verified and proven buildable |

Starting pins (checked 25-12-2026; confirm they install together in Phase 0):
`transformers==5.27.1`, `torch==2.13.0`, `gradio==6.34.0`, `pypdf==7.4.2`, `pdf2docx==0.5.13`, `python-docx==1.2.0`, `python-pptx==1.0.2`, `langdetect==1.0.9`.

### Known constraints: do not rediscover these
1. **`pipeline("summarization")` was removed in Transformers v5.** Use `AutoTokenizer` + `AutoModelForSeq2SeqLM` + `model.generate()`. The `zero-shot-classification` pipeline can be used if Phase 0 confirms it.
2. **The development Mac is Intel (x86_64).** Current PyTorch and PyMuPDF (used by `pdf2docx`) have no Intel Mac wheels. Develop and run in **Docker (Linux)**. Do not try to install the full stack on macOS.
3. **The app is delivered locally, and prepared for a Space** (changed 26-12-2026):
   - *Locally*, in Docker on the CPU. Install the CPU build of PyTorch to keep the image smaller.
   - *Hosted*, as a Gradio Space on ZeroGPU. New Docker Spaces need a paid plan; a free account can host two ZeroGPU Spaces only when it is more than 30 days old. The student's account was created on 25-12-2026, so this is not possible before late January 2027, and it has never been tested. The Space installs `requirements.txt` and `packages.txt` itself, needs a CUDA build of PyTorch, and gives each visitor a small daily GPU quota.
   - Keep the difference in `app.py` and the Hugging Face adapter. Services must not know where they run.
4. Models download on the first run. Keep them in a Docker volume so later runs, including the viva, work offline.
5. The summarization repository has only `.bin` weights, not safetensors. Pin the model revision and load with `weights_only=True`.
6. `pdf2docx` depends on PyMuPDF, which is AGPL or commercial. Acknowledge this in the report and keep the repository public.

## 4. Architecture
Layered design with ports and adapters. Dependencies point inwards only.

```mermaid
flowchart TD
    U[User] --> UI[ui: Gradio tabs]
    UI --> S[services: use cases]
    S --> D[domain: models, rules, errors]
    S --> P[ports: interfaces]
    HF[adapters: Hugging Face] -. implements .-> P
    PDF[adapters: pypdf, pdf2docx] -. implements .-> P
    LO[adapters: LibreOffice] -. implements .-> P
    APP[app.py: composition root] --> UI
    APP --> HF
    APP --> PDF
    APP --> LO
```

Rules:
- `domain` imports only the standard library.
- `services` never import Gradio, Transformers, pypdf or pdf2docx.
- `ui` holds no business logic. It calls a service and formats the result.
- Only `app.py` creates concrete adapters.
- One test enforces these import rules.

Patterns: Ports and Adapters, Dependency Injection, Strategy (summary length), Facade (services).

**Why this design:** models are slow and unavailable on the development Mac. Fakes that implement the ports let the logic tests run quickly without PyTorch.

## 5. Project structure
```text
documind/
├── app.py                     # composition root and Gradio launch
├── README.md                  # setup, usage, screenshots
├── ARCHITECTURE.md
├── requirements.txt           # runtime, pinned; also used by the Space
├── packages.txt               # LibreOffice and fonts for the Space
├── requirements-dev.txt
├── Dockerfile                 # Python, LibreOffice, fonts
├── compose.yaml               # local port and model cache volume
├── .dockerignore
├── .gitignore
├── pyproject.toml             # ruff, mypy, pytest settings
├── .github/workflows/ci.yml
├── src/documind/
│   ├── config.py              # limits, labels, model IDs and revisions
│   ├── domain/
│   │   ├── models.py          # frozen dataclasses
│   │   ├── errors.py
│   │   ├── page_ranges.py     # range parsing and grouping
│   │   ├── chunking.py
│   │   ├── fitting.py         # whole sentences within a character limit
│   │   └── summary_check.py
│   ├── ports.py               # Protocol interfaces
│   ├── services/
│   │   ├── validation.py
│   │   ├── document_reader.py
│   │   ├── summarization.py
│   │   ├── classification.py
│   │   ├── pdf_tools.py
│   │   ├── conversion.py
│   │   └── smart_split.py
│   ├── adapters/
│   │   ├── hf_models.py
│   │   ├── gpu.py                 # ZeroGPU on the Space, nothing elsewhere
│   │   ├── text_extractor.py
│   │   ├── pypdf_editor.py
│   │   ├── pdf2docx_converter.py
│   │   ├── libreoffice_converter.py
│   │   └── language_detector.py
│   └── ui/
│       ├── layout.py
│       ├── theme.py              # colours, with style.css and logo.svg
│       ├── work_folder.py         # temporary folder per request
│       └── handlers.py        # maps errors to friendly messages
├── tests/
│   ├── fakes.py
│   ├── unit/
│   └── integration/
├── evaluation/
│   ├── samples/               # self-written or openly licensed only
│   ├── results/               # saved output of evaluate.py
│   ├── scoring.py
│   ├── ratings.md             # human scores for the summaries
│   ├── ai-review.md           # AI scores for the summaries, labelled as such
│   └── evaluate.py
└── docs/
    ├── decisions.md
    ├── debugging-log.md
    ├── refactoring-log.md
    ├── ai-usage.md
    ├── DocuMind-report.docx
    └── DocuMind-slides.pptx
```

## 6. Core types and interfaces
```python
# domain/models.py: every dataclass is frozen and validates in __post_init__
class SummaryLength(Enum): SHORT; MEDIUM; DETAILED
CharacterLimit(characters: int)                  # invariant: at least 1; used instead of a length
PageRange(start: int, end: int)                  # invariant: 1 <= start <= end
Document(name: str, pages: tuple[str, ...])      # invariant: at least one page
Summary(text: str, source_words: int, summary_words: int,
        chunks: int, unsupported_numbers: tuple[str, ...])
Classification(label: str, confidence: float,    # invariant: 0 <= confidence <= 1
               scores: tuple[tuple[str, float], ...])
SplitSuggestion(page_range: PageRange, label: str, confidence: float,
                unclear_pages: tuple[int, ...])  # pages that took a neighbour's label

# ports.py
class SummarizerModel(Protocol):
    def count_tokens(self, text: str) -> int: ...
    def summarize(self, text: str, min_tokens: int, max_tokens: int) -> str: ...
class ClassifierModel(Protocol):
    def classify(self, text: str, labels: Sequence[str]) -> Mapping[str, float]: ...
class LanguageDetector(Protocol):
    def detect(self, text: str) -> str: ...
class TextExtractor(Protocol):
    def extract(self, path: Path) -> Document: ...
class PdfEditor(Protocol):
    def page_count(self, path: Path) -> int: ...
    def merge(self, paths: Sequence[Path], output: Path) -> None: ...
    def extract_pages(self, path: Path, pages: PageRange, output: Path) -> None: ...
class DocumentConverter(Protocol):
    def convert(self, source: Path, output: Path) -> None: ...
```

## 7. Specifications (contracts)
Write these in docstrings. Raise typed exceptions for bad user input. Use `assert` only for internal invariants, because Python can disable assertions.

| Operation | Preconditions | Postconditions |
|---|---|---|
| `summarize(text, length)` | 50+ words; at most 50,000 characters; English | Non-empty summary; correct word counts; never over a character limit; input unchanged |
| `classify(text)` | Non-blank; at least 2 distinct labels | Label belongs to configured labels; scores sorted high to low |
| `merge(paths)` | 2 to 10 valid, unencrypted PDFs | Output pages = sum of input pages; order kept |
| `split(path, ranges)` | Every range is within the document | One file per range; each has the expected page count |
| `convert(source)` | Real DOCX, PPTX or PDF within limits | Output exists, is non-empty and opens; source unchanged |
| `parse_ranges(text, total)` | `total >= 1` | Ordered valid ranges, or `InvalidPageRangeError` |
| `suggest(document)` | 2+ pages | Ranges are contiguous, do not overlap, and cover every page once |

## 8. Main algorithms
**Summarization**
1. Validate the text and detect its language.
2. Split into sentences, then pack them into chunks of at most 900 model tokens. Break up any single sentence that is longer.
3. Summarize each chunk. If there are several, join the partial summaries and summarize again.
4. Limit this reduction to 3 rounds so it always ends.
5. Compare numbers in the summary with the source and flag unsupported ones.

**Classification:** score the first 400 tokens. Below 0.50 confidence, display "Uncertain" with the top three labels. Treat 0.50 as a starting value and tune it using the evaluation.

**Smart Split**
1. Extract each page's text and classify it.
2. A page with little text or low confidence takes the previous page's label. If it is the first page, it takes the next confident label. If no page is confident, return one range.
3. Merge neighbouring pages with the same label into ranges.
4. Show an editable suggestion. Never split without confirmation.
Known limitation: two consecutive documents of the same type look like one.

## 9. Errors and security
```text
DocuMindError
├── ValidationError
│   ├── EmptyInputError
│   ├── InputTooShortError
│   ├── InputTooLongError
│   ├── UnsupportedLanguageError
│   ├── UnsupportedFileError
│   └── InvalidPageRangeError
├── DocumentError
│   ├── CorruptDocumentError
│   ├── EncryptedDocumentError
│   └── NoExtractableTextError      # scanned PDF; OCR not supported
├── ConversionError
└── ModelError
```
Handlers show a clear message for `DocuMindError`. For anything else, log the details and show a generic message with no stack trace.

| Threat | Control |
|---|---|
| Fake file extension | Check content: `%PDF-` header; DOCX is a ZIP containing `word/document.xml`; PPTX contains `ppt/presentation.xml` |
| Huge file or ZIP bomb | 20 MB per file, 100 pages, 200 MB total uncompressed DOCX or PPTX |
| Path traversal | Ignore user filenames for storage; generate safe names |
| Command injection | `subprocess.run([...], shell=False)`, 60 s timeout |
| Malicious Word file | Reject macros; use a separate temporary LibreOffice profile per job |
| Data leakage | Per-request temporary folders; remove intermediates; configure Gradio cache expiry; never log document text |
| Exposed secrets | The app needs no tokens; `.env` ignored by Git |
| Access from the network (local) | Publish the port as `127.0.0.1:7860:7860` only; never use Gradio `share=True` |
| Public visitors (Space) | Same limits for everyone; limited queue; per-request folders; no document text in logs |
| Document that loads remote content | LibreOffice must not fetch links or images from the network |
| Vulnerable packages | Pinned versions, pip-audit and bandit in CI |

When run locally, documents never leave the user's computer. On the hosted Space they are uploaded to Hugging Face's servers, so the page must say so and advise against private files. State both in the report.

## 10. User interface
Five tabs: **Summarize**, **Classify**, **Convert**, **Merge and Split**, **Smart Split**.
- Each tab has an input, one main button, a result, and a download where relevant.
- Show word count reduction beside a summary and confidence beside a label.
- Disable the button and show progress while working.
- State file limits before upload, and that AI output can be wrong.

`app.py` loads both models once at startup, on the CPU. Inside the container Gradio listens on `0.0.0.0`; Compose exposes it only to this computer at `http://localhost:7860`.

## 11. Testing and evaluation
The brief needs at least 10 unit tests. Target **35 or more** meaningful tests, with at least 90% coverage of `domain` and `services`.

| Area | Example cases |
|---|---|
| Validation | Empty, whitespace, too short, exactly at limit, over limit, non-English |
| Page ranges | `1-3,5`, spaces, `0`, `5-2`, letters, beyond last page |
| Chunking | One chunk, many chunks, very long sentence, no text lost |
| Summarization | One chunk, multi-chunk, model failure, empty model output |
| Classification | Correct label, low confidence, invalid score |
| Smart Split | All same, alternating, blank first page, no confident page, full coverage |
| Merge / split | Page totals, order, encrypted and corrupt files |
| Conversion | Success, timeout, missing output, fake extension |
| Architecture | Forbidden imports |

Unit tests use fakes. Integration tests, marked `integration`, use the real models and LibreOffice in Docker.

`evaluation/evaluate.py` measures:
- classification accuracy and a confusion table on at least 20 labelled samples;
- summary time and compression, plus human ratings (1 to 5) for accuracy and clarity on 10 texts (human ratings still open on 26-12-2026; a labelled AI review is in `evaluation/ai-review.md`);
- Smart Split boundaries found correctly on 5 combined PDFs;
- conversion success, with notes on lost formatting.

Report failures as well as successes. State that the sample is small.

## 12. Git, CI/CD and evidence
- Work on short feature branches and merge through pull requests. Use messages such as `feat: add page range parser`. This is a one-person project.
- **CI on every push:** ruff, mypy, unit tests with coverage, bandit, pip-audit. Unit tests must not need PyTorch.
- **On `main` after CI passes:** build the Docker image to prove that the app can be delivered. The deploy step for the Space stays off until `HF_SPACE` is set.
- Keep model files, uploads, generated files and `.env` out of Git.
- The README must let someone clone the repository and start the app with `docker compose up --build`.
- `docs/decisions.md`: options considered, choice, reason, trade-off.
- `docs/debugging-log.md`: at least two real bugs: symptom, cause, fix, regression test.
- `docs/refactoring-log.md`: at least two real before/after examples.
- `docs/ai-usage.md`: what AI produced, how it was checked, what was corrected.

## 13. Build phases
| Phase | Work | Done when |
|---|---|---|
| **0. Risk check** (25 Dec) | Docker image; both models; DOCX to PDF; PDF to DOCX; minimal Gradio page | All four work in Docker, the page opens, and it works offline after the first run |
| **1. Core** (25-26 Dec) | Structure, domain, ports, fakes, validation, CI | Unit tests and CI pass |
| **2. PDF tools** (26 Dec) | Merge, split, both conversions | Contracts pass on real files |
| **3. AI** (26-27 Dec) | Summarize, classify, summary check | Works with fakes and real models |
| **4. UI and packaging** (27 Dec) | Tabs, error messages, README, deployment files for a Space | All Must features work from a fresh clone |
| **5. Smart Split** (27 Dec) | Suggest, edit, confirm, split | Coverage rule tested |
| **6. Evidence** (28 Dec) | Evaluation, screenshots, report, slides, viva practice | Section 14 complete |

If time runs short, cut in this order: F7, then F8. Never cut tests, error handling, the README or the report.

## 14. CCP requirement checklist
| Requirement in the brief | Where it is met |
|---|---|
| Two techniques with Hugging Face models | F1 summarization, F2 zero-shot classification |
| Interactive user interface | Section 10 |
| Logic separate from UI, with specifications | Sections 4, 6, 7 |
| Empty / long text, unsupported language, model failure | Sections 7, 9 |
| At least 10 unit tests | Section 11 |
| Meaningful Git history | Section 12 |
| Deploy on Spaces; submit repository/app link and screenshots | **Partly met:** GitHub link, screenshots and a live Docker demo. Not on Spaces; see constraint 3 |
| Clean code, refactoring, debugging, secure coding, CI/CD | Sections 4, 9, 12 |
| Justify decisions, examine results, limitations | Sections 3, 8, 11 |
| Verify AI-generated code | Section 12, `ai-usage.md` |
| Report | Problem, objectives, methodology, tools and techniques, implementation, results and analysis, challenges, recommendations, conclusion, references |
| PowerPoint and viva demo | Phase 6; start the app and test it offline before the viva |

## 15. First prompt for Claude Code
```text
Read ARCHITECTURE.md completely. Start with Phase 0 only.
First tell me your plan and anything in the document you think is wrong or risky.
Then build the smallest Docker setup that proves both Hugging Face models,
DOCX to PDF and PDF to DOCX work. Show me the real output.
Do not start Phase 1 or commit until I approve.
```
