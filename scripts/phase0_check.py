"""Phase 0 risk check: run both models and both conversions for real.

Prints actual output and exits with status 1 if any check fails.
Run everything, or name groups to run them separately: summarize, classify, convert.
"""

import subprocess
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from pathlib import Path

SUMMARIZER = ("sshleifer/distilbart-cnn-12-6", "a4f8f3ea906ed274767e9906dbaede7531d660ff")
CLASSIFIER = (
    "MoritzLaurer/deberta-v3-base-zeroshot-v2.0",
    "8e7e5af5983a0ddb1a5b45a38b129ab69e2258e8",
)
LABELS = ["assignment", "research paper", "report", "resume", "invoice", "legal", "letter"]

ARTICLE = """The city library reopened on Monday after a renovation that lasted 14 months and
cost 3.2 million dollars. The building now has 40 study rooms, a children's area and a repair
workshop where visitors can borrow tools. During the closure, staff ran a mobile library that
visited 25 neighbourhoods each week. The director said that visits had fallen before the project
because the old building had few power sockets and poor heating. Membership remains free for
residents, and opening hours have been extended until 9 pm on weekdays. The council plans to
review visitor numbers after six months before deciding whether to renovate two smaller branches."""

INVOICE = """INVOICE No. 1042. Bill to: Northwind Traders. Date: 3 March. 10 x office chairs at
$85.00 = $850.00. Delivery $40.00. Subtotal $890.00. Tax $89.00. Total due $979.00. Payment is due
within 30 days by bank transfer to the account below."""


def check_summarizer(_: Path) -> None:
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    name, revision = SUMMARIZER
    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
    model = AutoModelForSeq2SeqLM.from_pretrained(
        name, revision=revision, weights_only=True, dtype=torch.float32
    ).eval()
    print(f"  load: {time.perf_counter() - start:.1f}s")
    start = time.perf_counter()
    inputs = tokenizer(ARTICLE, return_tensors="pt", truncation=True, max_length=1024)
    with torch.inference_mode():
        output = model.generate(**inputs, min_length=30, max_length=90)
    summary = tokenizer.decode(output[0], skip_special_tokens=True).strip()
    print(f"  generate: {time.perf_counter() - start:.1f}s")
    print(f"  {len(ARTICLE.split())} words -> {len(summary.split())} words: {summary}")
    assert summary
    assert len(summary.split()) < len(ARTICLE.split())


def check_classifier(_: Path) -> None:
    import torch
    from transformers import pipeline

    name, revision = CLASSIFIER
    start = time.perf_counter()
    # The stored weights look like float16, which is a poor fit for CPUs.
    classify = pipeline(
        "zero-shot-classification", model=name, revision=revision, dtype=torch.float32, device="cpu"
    )
    print(f"  load: {time.perf_counter() - start:.1f}s")
    start = time.perf_counter()
    result = classify(INVOICE, LABELS, hypothesis_template="This document is a {}.")
    print(f"  classify: {time.perf_counter() - start:.1f}s")
    for label, score in zip(result["labels"], result["scores"], strict=True):
        print(f"    {label:15} {score:.3f}")
    assert result["labels"][0] == "invoice"


def check_docx_to_pdf(work: Path) -> None:
    from docx import Document
    from pypdf import PdfReader

    document = Document()
    document.add_heading("Quarterly report", level=1)
    document.add_paragraph("Revenue grew by 12 percent.")
    table = document.add_table(rows=2, cols=2)
    for cell, text in zip(table._cells, ["Item", "Total", "Chairs", "850"], strict=True):
        cell.text = text
    source = work / "sample.docx"
    document.save(source)

    start = time.perf_counter()
    subprocess.run(
        [
            "soffice",
            f"-env:UserInstallation=file://{work}/lo-profile",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(work),
            str(source),
        ],
        check=True,
        timeout=60,
        capture_output=True,
    )
    reader = PdfReader(work / "sample.pdf")
    text = " ".join(reader.pages[0].extract_text().split())
    print(f"  {time.perf_counter() - start:.1f}s, {len(reader.pages)} page(s): {text}")
    assert "Revenue grew by 12 percent." in text
    assert "850" in text


def check_pdf_to_docx(work: Path) -> None:
    from docx import Document
    from pdf2docx import Converter

    start = time.perf_counter()
    converter = Converter(str(work / "sample.pdf"))
    try:
        converter.convert(str(work / "back.docx"))
    finally:
        converter.close()
    document = Document(str(work / "back.docx"))
    text = " ".join(p.text for p in document.paragraphs if p.text.strip())
    cells = [c.text.strip() for t in document.tables for r in t.rows for c in r.cells]
    print(f"  {time.perf_counter() - start:.1f}s, text: {text!r}, table cells: {cells}")
    assert "Revenue grew by 12 percent." in text


Check = Callable[[Path], None]
GROUPS: dict[str, dict[str, Check]] = {
    "summarize": {"summarization model": check_summarizer},
    "classify": {"zero-shot classification model": check_classifier},
    # PDF to DOCX reads the PDF made by the first conversion, so these stay together.
    "convert": {"DOCX to PDF": check_docx_to_pdf, "PDF to DOCX": check_pdf_to_docx},
}


def main(names: list[str]) -> int:
    unknown = set(names) - set(GROUPS)
    if unknown:
        print(f"Unknown group(s): {sorted(unknown)}. Choose from {list(GROUPS)}")
        return 2
    checks = {k: v for name in names or GROUPS for k, v in GROUPS[name].items()}
    failed = []
    with tempfile.TemporaryDirectory() as folder:
        for name, check in checks.items():
            print(f"\n== {name}")
            try:
                check(Path(folder))
                print("  PASS")
            except Exception:
                traceback.print_exc()
                print("  FAIL")
                failed.append(name)
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
