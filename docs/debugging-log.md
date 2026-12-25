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
