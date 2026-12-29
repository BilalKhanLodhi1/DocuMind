# Refactoring log

Both examples are in the Git history. The commands show the exact change.

## 1. Share the safe way to open a PDF (25 Dec 2026)
- **Before** (`7754efd`): `_open` and `_translated_errors` were private helpers in
  `pypdf_editor.py`. The new text extractor needed the same checks for passwords, empty files and
  damage.
- **Problem:** copying them would create two versions of security checks, which can drift apart.
- **After** (`6d970e7`): they became `open_pdf` and `translated_pdf_errors`, and
  `text_extractor.py` uses them:

  ```python
  def _pdf_pages(path: Path) -> tuple[str, ...]:
      with translated_pdf_errors(), open_pdf(path) as reader:
          return tuple(page.extract_text() for page in reader.pages)
  ```
- **Behaviour:** unchanged for merge and split. The existing tests passed without edits.
- **See it:** `git diff 7754efd 6d970e7 -- src/documind/adapters/pypdf_editor.py`

## 2. One way to load both models (25 Dec 2026)
- **Before** (`6d970e7`): each model class passed its own name and revision to Transformers, and
  Transformers decided when to use the network.
- **Problem:** fixing the slow offline start (bug 6) would have needed the same logic twice.
- **After** (`89353b0`): each class only describes how to load a folder. One function decides where
  the folder comes from:

  ```python
  try:
      load(snapshot_download(name, revision=revision, local_files_only=True))
  except OSError:  # Never downloaded, or a download was interrupted.
      load(snapshot_download(name, revision=revision, allow_patterns=_MODEL_FILES))
  ```
- **Benefit:** the rule is in one place and can be tested without loading a real model
  (`tests/integration/test_model_loading.py`).
- **Behaviour:** the results are the same. The offline start changed on purpose.
- **See it:** `git diff 6d970e7 89353b0 -- src/documind/adapters/hf_models.py`
