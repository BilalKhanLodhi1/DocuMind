---
title: DocuMind
emoji: 📄
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: 6.34.0
python_version: 3.12.12
app_file: app.py
short_description: Summarize, classify, convert, merge and split documents
models:
  - sshleifer/distilbart-cnn-12-6
  - MoritzLaurer/deberta-v3-base-zeroshot-v2.0
preload_from_hub:
  - sshleifer/distilbart-cnn-12-6 config.json,merges.txt,pytorch_model.bin,tokenizer_config.json,vocab.json a4f8f3ea906ed274767e9906dbaede7531d660ff
  - MoritzLaurer/deberta-v3-base-zeroshot-v2.0 added_tokens.json,config.json,model.safetensors,special_tokens_map.json,spm.model,tokenizer.json,tokenizer_config.json 8e7e5af5983a0ddb1a5b45a38b129ab69e2258e8
---

# DocuMind

One app for common document jobs, with AI that reads the document.

| Tool | What it does |
|---|---|
| Summarize | Shortens text, a PDF, a Word file or a PowerPoint file to the length you choose, even in characters, and lists numbers that are not in the source |
| Classify | Recognises assignments, research papers, reports, resumes, invoices, legal documents and letters |
| Convert | Word or PowerPoint to PDF, and PDF to Word |
| Merge and split | Joins PDFs in your order, or splits one by ranges such as `1-3,5,8-10` |
| Smart Split | Finds the separate documents inside a combined PDF, lets you correct the result, then splits |

![The Summarize tab](docs/images/summarize.png)

## Run it on your computer

You need [Docker](https://docs.docker.com/get-started/get-docker/), about 6 GB of free disk space
and 4 GB of memory for Docker.

```bash
git clone https://github.com/BilalKhanLodhi1/DocuMind.git
cd DocuMind
docker compose up --build
```

Open <http://localhost:7860> when the terminal shows `Running on local URL`. The first start
downloads two AI models (1.6 GB). After that it works without the internet. Press `Ctrl+C` to stop.

## Privacy

- **On your computer:** documents never leave it. Only this computer can open the page.
- **On the public demo:** files are uploaded to Hugging Face's servers. Do not use private documents.
- Uploads and results are temporary and are deleted automatically. Document text is never logged.

## Limits

- English only. Files up to 20 MB and 100 pages; text up to 50,000 characters.
- Scanned documents, password-protected files, macros and old `.doc` and `.ppt` files are not
  supported.
- A length in characters is a maximum. Summaries use whole sentences, so they are usually a little
  shorter, and clearly shorter below about 200 characters.
- PowerPoint summaries include the speaker notes, but not text in charts or pictures.
- Summaries can miss the main point or contain mistakes. Always check important facts.
- Smart Split cannot separate two documents of the same type in a row.
- PDF to Word loses heading and list styles, and can turn tables without borders into plain text.

## Development

```bash
docker compose run --rm test                 # fast tests, no AI models needed
docker compose build app                     # then:
docker compose run --rm --build integration  # real models and tools; start the app once first
```

- [ARCHITECTURE.md](ARCHITECTURE.md): design, rules and specifications
- [docs/decisions.md](docs/decisions.md): choices and their trade-offs
- [docs/debugging-log.md](docs/debugging-log.md): real bugs and how they were fixed
- [evaluation/README.md](evaluation/README.md): measured results and how to repeat them
- [docs/refactoring-log.md](docs/refactoring-log.md): how the code was improved
- [docs/ai-usage.md](docs/ai-usage.md): what AI produced and how it was checked

The layers are `domain` (rules), `services` (use cases), `ports` (interfaces), `adapters` (real tools)
and `ui` (the page). `app.py` connects them.

## Credits

Built with Gradio, Transformers, PyTorch, pypdf, python-docx, python-pptx, langdetect and LibreOffice.
pdf2docx uses PyMuPDF, which is licensed under the AGPL or a commercial licence.
