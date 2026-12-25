# Debugging log

## Bug 1: the summarizer downloaded twice (25 Dec 2026)
- **Symptom:** on the first run, a second large file began downloading into the summarizer's
  folder although its 1.2 GB of weights were already there. The classifier download stalled.
- **Cause:** the pinned revision has no safetensors file, so Transformers 5 fetches an
  automatically converted copy from another revision (`e9f0c28...`). This also bypasses our pin.
- **Found by:** listing the files in the model volume, then reading `modeling_utils.py`.
- **Fix:** `ENV DISABLE_SAFETENSORS_CONVERSION=1` in the Dockerfile.
- **Regression test:** `test_image_does_not_download_an_unpinned_model_copy`. It checks that the
  setting is present; it does not repeat the download.

## Bug 2: password-protected PDFs were called "damaged" (25 Dec 2026)
- **Symptom:** the integration test for an AES-encrypted PDF failed. The user would have seen
  "The PDF is damaged" instead of being told about the password.
- **Cause:** pypdf needs the optional `cryptography` library even to open such a file. It raised
  `DependencyError` before our `is_encrypted` check ran, and our general handler treated every
  unknown error as damage.
- **Fix:** `pypdf_editor.py` turns `DependencyError` on opening into `EncryptedDocumentError`.
- **Regression test:** `test_encrypted_pdf_is_refused`. The unit tests could not find this,
  because they use a fake PDF editor.

## Bug 3: short summaries stopped in the middle of a sentence (25 Dec 2026)
- **Symptom:** a real summary ended with "Large trees held back". All tests passed at the time.
- **Cause:** the model is cut off when it reaches the maximum length.
- **Fix:** `_tidy` in `summarization.py` drops an unfinished last sentence when a complete one
  comes before it.
- **Regression tests:** `test_unfinished_last_sentence_is_dropped`, and a check on the last
  character in the real-model test.

## Bug 4: "Detailed" gave the same summary as "Medium" (25 Dec 2026)
- **Symptom:** identical summaries for both choices on texts of 100 to 160 words.
- **Cause:** first, one length cap applied to both choices. After that was fixed, the model still
  stopped at the same sentence, because the minimum for Detailed (70 tokens) was barely above the
  length of the Medium summary (67 tokens).
- **Fix:** each choice has its own share of the source, and the minimum is two thirds of the
  maximum. Raw outputs were compared before choosing 80 percent for Detailed.
- **Regression tests:** `test_longer_choices_allow_longer_summaries` and
  `test_summary_is_shorter_and_grows_with_the_choice`.
- **Limit:** the model ends at whole sentences, so two choices can still match on some texts.

## Bug 5: a button stayed on "Working…" after an error (25 Dec 2026)
- **Symptom:** after a wrong page range, the message was shown but the Split button stayed
  disabled until the page was reloaded.
- **Cause:** the button was enabled again in a Gradio `then` step. The documentation says it runs
  after failures too, but in Gradio 6.34 it did not run in the browser.
- **Found by:** using the real page in Chrome. The HTTP tests had passed, because they call the
  action directly and never see the button.
- **Fix:** separate `success` and `failure` steps in `layout.py`. Checked again in Chrome.
- **Regression test:** `test_every_button_is_enabled_again_after_success_and_failure`.

## Bug 6: the app took minutes to start without internet (25 Dec 2026)
- **Symptom:** with the network off, the page was not ready after 50 seconds. The log showed
  "Temporary failure in name resolution" and repeated retries.
- **Cause:** Transformers asks Hugging Face about each model on every start, even when the files are
  saved. Earlier offline checks had set `HF_HUB_OFFLINE=1`, which hid the problem.
- **Fix:** `_load_saved_or_download` in `hf_models.py` uses the saved copy first. The revision is
  pinned, so there is nothing to update. An offline start now takes about 12 seconds.
- **Regression test:** `test_network_is_used_only_when_files_are_missing`.

## Bug 7: the coverage report left out whole functions (25 Dec 2026)
- **Symptom:** `page_ranges.py` still had 21 statements after a new function was added.
- **Cause:** a setting meant to skip `...` placeholder lines also matched type hints such as
  `tuple[str, ...]`. Coverage then ignores the entire function. Reports of 100% before this fix
  did not include those functions.
- **Fix:** the pattern in `pyproject.toml` now matches only a line that is nothing but `...`.
  The count rose from 395 to 476 statements, and coverage was still 100%.
- **Check:** compare the statement count with the file when a number does not change as expected.

## Bug 8: a hidden number could block every summary (25 Dec 2026)
- **Symptom:** found before release. After typing 50 characters and switching to "Short", the
  summary would still have been refused, because of a box that was no longer visible.
- **Cause:** Gradio checks a number box's minimum and maximum even while the box is hidden.
- **Fix:** the box has no limits of its own. The service checks the number only when it is used, and
  its message is clearer.
- **Regression test:** `test_an_unusable_number_matters_only_when_it_is_chosen`.
