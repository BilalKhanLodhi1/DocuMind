# Decisions

Each entry gives the options, the choice, the reason and the trade-off.

## 1. Turn off automatic safetensors conversion (25 Dec 2026)
- **Options:** leave the Transformers default; switch model; set `DISABLE_SAFETENSORS_CONVERSION=1`.
- **Choice:** set the variable in the Dockerfile.
- **Reason:** the default downloads a second 1.2 GB copy from a revision we did not pin.
- **Trade-off:** we load the `.bin` file, so `weights_only=True` must stay.

## 2. Load the classifier as float32 (25 Dec 2026)
- **Options:** keep the stored float16; convert to float32.
- **Choice:** float32. All 202 stored tensors are float16.
- **Reason:** float16 is aimed at GPUs and can be slow or unsupported on a CPU. We did not
  measure float16 speed ourselves.
- **Trade-off:** about twice the memory for this model.

## 3. Page ranges keep the user's order and may overlap (25 Dec 2026)
- **Options:** sort and reject overlaps; keep exactly what the user typed.
- **Choice:** keep it, but reject the same range twice.
- **Reason:** each range becomes its own file, and one page may be wanted in two files.
- **Trade-off:** an accidental overlap such as `1-3,3-5` is not reported.

## 4. Run unit tests in a small container (25 Dec 2026)
- **Options:** the app image (3 GB); Python on each member's machine; a small test image.
- **Choice:** a `test` service in `compose.yaml` without PyTorch.
- **Reason:** same Python 3.12 for everyone, and it proves the logic does not need PyTorch.
- **Trade-off:** a second, small image to build.

## 5. Accept one known Pillow vulnerability for now (25 Dec 2026)
- **Issue:** GHSA-rr9w-vmjp-9cg9 (CVE-2026-137940) in Pillow 13.0.0, which Gradio needs. Dividing
  with `ImageMath` can crash the program. No fixed version exists yet.
- **Options:** block all work until a fix; ignore every audit result; ignore this one ID.
- **Choice:** ignore this ID only.
- **Reason:** DocuMind does not use `ImageMath`, and a search of the installed Python packages
  found no use of it outside Pillow.
- **Trade-off:** it must be reviewed again. Remove the exception when Pillow releases a fix.

## 6. Host on a free ZeroGPU Space (25 Dec 2026)
- **Status:** replaced by decision 19 on 26 Dec 2026.
- **Options:** local demo only; Docker Space with PRO ($9 a month); Gradio Space on ZeroGPU (free).
- **Choice:** ZeroGPU, and keep Docker for development and as the offline backup.
- **Reason:** the brief asks for Spaces, and new Docker Spaces now need a paid plan.
- **Trade-off:** a second environment to support, daily GPU quotas for visitors, and documents
  sent to the Space leave the user's computer.

## 7. Fail a PDF to Word conversion if any page fails (25 Dec 2026)
- **Options:** keep the pdf2docx default, which skips a failed page and reports success; or fail.
- **Choice:** fail with a clear message (`raw_exceptions=True`).
- **Reason:** a document with a missing page and no warning is worse than an error.
- **Trade-off:** one bad page stops the whole conversion.

## 8. Remote links inside Word files (25 Dec 2026)
- **Risk:** on a public server, an uploaded file could make LibreOffice request internal addresses.
- **Checked:** five kinds of remote link (image, older VML image, picture field, text field and
  template). LibreOffice 26.8.3 requested none of them, even with default settings.
- **Choice:** still block remote links, macros and active content in each job's profile.
- **Reason:** a second layer costs nothing and protects us if the default changes.
- **Trade-off:** none seen in our tests.

## 9. Limit summary length by the size of the source (25 Dec 2026)
- **Options:** fixed lengths for every text; a share of the source with an upper limit.
- **Choice:** at most 30, 50 or 80 percent of the source, and at most 60, 130 or 250 tokens.
- **Reason:** a fixed 250 tokens would ask for more text than a short source contains.
- **Trade-off:** more to explain. Asking for more also lowers quality: with a minimum of 100 tokens
  for a 150-token text, the model wrote "every new new tree".

## 10. No language check for classification (25 Dec 2026)
- **Options:** require English, as for summaries; accept any text.
- **Choice:** accept any text that is not blank, as the specification says.
- **Reason:** language detection is unreliable on short texts made of names and numbers, such as
  invoices, and would refuse valid documents.
- **Trade-off:** labels for other languages are not tested. The page must say English only.

## 11. One code base for Docker and ZeroGPU (25 Dec 2026)
- **Options:** a separate Space version; checks for the environment in many places; one wrapper.
- **Choice:** `adapters/gpu.py` borrows a GPU when the `spaces` package exists and otherwise does
  nothing. `requirements.txt` names plain `torch`; the Dockerfile installs the CPU build first.
- **Reason:** services and tests stay the same everywhere.
- **Trade-off:** each model call asks for a GPU separately, so a long text makes several requests.
  The wrapper is tested with an imitation; only the real Space can prove it fully.

## 12. Show errors without details (25 Dec 2026)
- **Options:** show or log the full error; log only the error type and code location.
- **Choice:** the second. The error's own text is not logged.
- **Reason:** a library's error can quote the document, and logs must never contain document text.
- **Trade-off:** some bugs are harder to investigate.

## 13. One processor thread per real core (25 Dec 2026)
- **Options:** the PyTorch default (12 threads in Docker on this Mac); fewer.
- **Choice:** half of the reported processors, at least 2.
- **Measured:** the same summary took 4.4 and 4.1 s with 12 threads, 2.9 and 2.8 s with 6, and
  2.8 s with 4.
- **Trade-off:** on a machine whose processors are all real cores, half of them stay idle.

## 14. Show unclear pages in Smart Split (25 Dec 2026)
- **Options:** follow the grouping rule silently; also list the pages that were unclear.
- **Choice:** list them in the suggestion.
- **Reason:** in a trial, a resume scored 0.46, just under the 0.50 limit, and was grouped with the
  report before it. In an 11-page PDF, the list pointed to that page.
- **Trade-off:** one more column to explain. The limit was not changed to fit this one trial.

## 15. Keep the confidence limit at 0.50 (25 Dec 2026)
- **Options:** 0.30 to 0.80, compared in `evaluation/results/classify.json`.
- **Choice:** keep 0.50.
- **Reason:** on 21 samples, all 20 answers above 0.50 were right and the one wrong answer scored
  0.41. Limits from 0.50 to 0.70 gave the same result, and 0.80 hid one right answer.
- **Trade-off:** 21 samples are too few to prove a best value. In an earlier trial a correct resume
  scored 0.46, so some right answers will be shown as uncertain.

## 16. A length in characters is a maximum (25 Dec 2026)
- **Request:** the user decides how many characters a summary has, and PowerPoint files are accepted.
- **Options:** cut the text at exactly that character; add a shortened sentence to fill the space;
  keep whole sentences and come as close as possible.
- **Choice:** whole sentences, never more than the number. The page shows both counts.
- **Reason:** an exact cut usually stops inside a word and can change the meaning.
- **Measured:** with ten articles, an average of 84 percent of the number was used at 100
  characters, 89 percent at 200 and 96 percent at 400.
- **Tried and removed:** a second, longer draft when the first was too short. It needs
  twice as many model runs and chose less important sentences.
- **Trade-off:** the number is not hit exactly.

## 17. PowerPoint text gets full stops (25 Dec 2026)
- **Choice:** each line of a slide ends with a full stop if it has none. Speaker notes are included.
- **Reason:** bullet points rarely have one, and the model would read them as one long sentence.
- **Trade-off:** slides hold keywords, so their summaries read less smoothly than those of articles.

## 18. A designed page instead of Gradio's default look (25 Dec 2026)
- **Request:** a professional, corporate front end.
- **Options:** Gradio's built-in themes; a separate web front end (such as React); a theme and style
  sheet on top of Gradio.
- **Choice:** a theme and one style sheet, with a header, one card for input and one for results, and
  light and dark colours that follow the computer's setting.
- **Reason:** a separate front end would be a second application to test and host. Only the `ui`
  layer changed. Nothing is loaded from the web, so the page still works offline.
- **Trade-off:** some rules depend on Gradio's page structure. Its version is pinned, and the page
  must be looked at again after an upgrade.

## 19. Deliver from GitHub and run locally, without a Space for now (26 Dec 2026)
- **Problem:** Hugging Face hosts Python Spaces only for paid plans, or on ZeroGPU for free accounts
  older than 30 days. The project's account was created on 25 Dec 2026. Decision 6 missed this.
- **Options:** PRO for one month ($9); GitHub Codespaces; the repository, screenshots and a live
  demo on a laptop.
- **Choice:** the repository, screenshots and a live demo.
- **Reason:** it is free, it works without internet, and it is already tested from a fresh clone.
- **Trade-off:** the brief asks for Spaces, so that requirement is not met yet, and there is no link
  that opens the app. The deployment files stay in the project but are untested on a real Space.
