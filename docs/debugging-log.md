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
