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
