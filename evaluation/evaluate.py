"""Measures DocuMind with the real models and tools, and saves every result.

Run one part or more: classify, summarize, characters, longest, split, convert.
Results go to evaluation/results. Failures are kept, never hidden.
"""

import json
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

import docx
import pymupdf

from documind import config
from documind.adapters.hf_models import HuggingFaceClassifier, HuggingFaceSummarizer
from documind.adapters.language_detector import LangdetectDetector
from documind.adapters.libreoffice_converter import LibreOfficeConverter
from documind.adapters.pdf2docx_converter import Pdf2DocxConverter
from documind.adapters.pypdf_editor import PypdfEditor
from documind.adapters.text_extractor import FileTextExtractor
from documind.domain.models import CharacterLimit, SummaryLength
from documind.services.classification import ClassificationService
from documind.services.conversion import ConversionService
from documind.services.smart_split import SmartSplitService
from documind.services.summarization import SummarizationService
from evaluation.scoring import accuracy, boundaries, precision_recall, words_kept

SAMPLES = ROOT / "evaluation" / "samples"
RESULTS = ROOT / "evaluation" / "results"

# Each PDF is a list of documents, and each document is a list of pages. "+" marks the
# second page of a document and "" is a blank page.
COMBINED = {
    "A simple": [["invoice-1"], ["letter-1"], ["report-1", "+report-1"]],
    "B with a blank page": [["resume-1", "+resume-1", ""], ["legal-1", "+legal-1"], ["invoice-2"]],
    "C long documents": [
        ["research-paper-1", "+research-paper-1"],
        ["assignment-1", "+assignment-1"],
        ["letter-2"],
    ],
    "D same type in a row": [["invoice-1"], ["invoice-3"], ["report-2"]],
    "E single pages": [["legal-2"], ["letter-3"], ["assignment-2"], ["resume-2"]],
}


def read(folder: str, name: str) -> str:
    return (SAMPLES / folder / f"{name}.txt").read_text(encoding="utf-8")


def classify() -> dict[str, Any]:
    service = ClassificationService(HuggingFaceClassifier(), FileTextExtractor())
    rows = []
    for path in sorted((SAMPLES / "documents").glob("*.txt")):
        expected = path.stem.rsplit("-", 1)[0].replace("-", " ")
        start = time.perf_counter()
        result = service.classify(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "sample": path.stem,
                "expected": expected,
                "predicted": result.label,
                "confidence": round(result.confidence, 3),
                "seconds": round(time.perf_counter() - start, 2),
            }
        )
    limits = {}
    for limit in (0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        shown = [(r["expected"], r["predicted"]) for r in rows if r["confidence"] >= limit]
        limits[str(limit)] = {
            "shown as certain": len(shown),
            "of these correct": sum(a == b for a, b in shown),
        }
    confusion = Counter(f"{r['expected']} -> {r['predicted']}" for r in rows)
    return {
        "samples": len(rows),
        "accuracy": accuracy([(r["expected"], r["predicted"]) for r in rows]),
        "confusion": dict(sorted(confusion.items())),
        "confidence limits": limits,
        "rows": rows,
    }


def summarize() -> dict[str, Any]:
    service = _summaries()
    rows = []
    for path in sorted((SAMPLES / "articles").glob("*.txt")):
        start = time.perf_counter()
        result = service.summarize(path.read_text(encoding="utf-8"), SummaryLength.MEDIUM)
        rows.append(
            {
                "sample": path.stem,
                "source words": result.source_words,
                "summary words": result.summary_words,
                "shorter by": round(1 - result.summary_words / result.source_words, 2),
                "seconds": round(time.perf_counter() - start, 1),
                "unsupported numbers": list(result.unsupported_numbers),
                "summary": result.text,
            }
        )
    return {
        "average seconds": round(sum(r["seconds"] for r in rows) / len(rows), 1),
        "average shorter by": round(sum(r["shorter by"] for r in rows) / len(rows), 2),
        "rows": rows,
    }


def characters() -> dict[str, Any]:
    """Compare the length of a summary with the number of characters asked for."""
    service = _summaries()
    rows = []
    for path in sorted((SAMPLES / "articles").glob("*.txt")):
        for limit in (100, 200, 400):
            result = service.summarize(path.read_text(encoding="utf-8"), CharacterLimit(limit))
            rows.append(
                {
                    "sample": path.stem,
                    "asked for": limit,
                    "received": len(result.text),
                    "unsupported numbers": list(result.unsupported_numbers),
                    "summary": result.text,
                }
            )
    used = {}
    for limit in (100, 200, 400):
        shares = [round(100 * r["received"] / limit) for r in rows if r["asked for"] == limit]
        used[str(limit)] = {
            "lowest percent": min(shares),
            "average percent": round(sum(shares) / len(shares)),
            "highest percent": max(shares),
        }
    return {
        "over the limit": sum(r["received"] > r["asked for"] for r in rows),
        "shortened with an ellipsis": sum(r["summary"].endswith("\u2026") for r in rows),
        "used": used,
        "rows": rows,
    }


def longest() -> dict[str, Any]:
    """Time the longest text the app accepts."""
    articles = [path.read_text(encoding="utf-8") for path in (SAMPLES / "articles").glob("*.txt")]
    text = "\n\n".join(articles * 20)[: config.MAX_TEXT_CHARACTERS]
    service = _summaries()
    start = time.perf_counter()
    result = service.summarize(text, SummaryLength.DETAILED)
    return {
        "characters": len(text),
        "chunks": result.chunks,
        "seconds": round(time.perf_counter() - start, 1),
        "source words": result.source_words,
        "summary words": result.summary_words,
    }


def split() -> dict[str, Any]:
    extractor = FileTextExtractor()
    service = SmartSplitService(
        ClassificationService(HuggingFaceClassifier(), extractor), extractor
    )
    rows, all_expected, all_found, all_correct = [], 0, 0, 0
    with tempfile.TemporaryDirectory() as folder:
        for name, documents in COMBINED.items():
            path = Path(folder) / "combined.pdf"
            _write_pdf(path, [page for pages in documents for page in pages])
            start = time.perf_counter()
            suggestions = service.suggest(path, lambda done, total: None)
            expected = boundaries([len(pages) for pages in documents])
            found = boundaries([len(item.page_range) for item in suggestions])
            precision, recall = precision_recall(expected, found)
            all_expected += len(expected)
            all_found += len(found)
            all_correct += len(expected & found)
            rows.append(
                {
                    "pdf": name,
                    "expected starts": sorted(expected),
                    "found starts": sorted(found),
                    "precision": round(precision, 2),
                    "recall": round(recall, 2),
                    "labels": [f"{item.page_range} {item.label}" for item in suggestions],
                    "unclear pages": [page for item in suggestions for page in item.unclear_pages],
                    "seconds": round(time.perf_counter() - start, 1),
                }
            )
    return {
        "boundaries": all_expected,
        "found": all_found,
        "correct": all_correct,
        "exact PDFs": sum(r["expected starts"] == r["found starts"] for r in rows),
        "rows": rows,
    }


def convert() -> dict[str, Any]:
    """Convert Word to PDF and back, and compare what is left."""
    service = ConversionService(
        LibreOfficeConverter("docx"),
        LibreOfficeConverter("pptx"),
        Pdf2DocxConverter(),
        PypdfEditor(),
    )
    rows = []
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        image = folder / "image.png"
        pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 120, 60))
        pixels.clear_with(90)
        pixels.save(image)
        for title, build in WORD_FILES.items():
            source, pdf, back = folder / "in.docx", folder / "out.pdf", folder / "back.docx"
            document = docx.Document()
            build(document, image)
            document.save(source)
            row: dict[str, Any] = {"file": title}
            try:
                service.to_pdf(source, pdf)
                with pymupdf.open(pdf) as pages:
                    pdf_text = " ".join(page.get_text() for page in pages)
                before = _describe(source)
                row["Word to PDF words kept"] = round(words_kept(before["text"], pdf_text), 3)
                service.to_word(pdf, back)
                after = _describe(back)
                row["PDF to Word words kept"] = round(words_kept(pdf_text, after["text"]), 3)
                for part in ("tables", "images", "headings", "lists", "bold"):
                    if before[part]:
                        row[f"{part} before, after"] = [before[part], after[part]]
            except Exception as error:  # A failed file is a result, not a crash.
                row["failed"] = f"{type(error).__name__}: {error}"
            rows.append(row)
    return {"files": len(rows), "failed": sum("failed" in r for r in rows), "rows": rows}


def _summaries() -> SummarizationService:
    return SummarizationService(HuggingFaceSummarizer(), LangdetectDetector(), FileTextExtractor())


def _write_pdf(path: Path, pages: list[str]) -> None:
    with pymupdf.open() as document:
        for name in pages:
            page = document.new_page()
            if name:
                folder = "continued" if name.startswith("+") else "documents"
                text = read(folder, name.lstrip("+"))
                left = page.insert_textbox((60, 60, 535, 780), text, fontsize=11)
                if left < 0:
                    raise ValueError(f"{name} does not fit on a page")
        document.save(path)


def _describe(path: Path) -> dict[str, Any]:
    document = docx.Document(str(path))
    styles = [paragraph.style.name for paragraph in document.paragraphs]
    return {
        "text": FileTextExtractor().extract(path).text,
        "tables": len(document.tables),
        "images": len(document.inline_shapes),
        "headings": sum(style.startswith("Heading") for style in styles),
        "lists": sum(style.startswith("List") for style in styles),
        "bold": sum(bool(run.bold) for p in document.paragraphs for run in p.runs),
    }


def _plain(document: Any, image: Path) -> None:
    document.add_heading("Water report", level=1)
    document.add_paragraph(read("documents", "report-1"))
    document.add_paragraph().add_run("Important: two sites exceeded the limit.").bold = True


def _lists(document: Any, image: Path) -> None:
    document.add_heading("Shopping", level=2)
    for item in ("Paper", "Pens", "Folders"):
        document.add_paragraph(item, style="List Bullet")
    for item in ("Order", "Check", "Pay"):
        document.add_paragraph(item, style="List Number")


def _table(document: Any, image: Path, style: str | None) -> None:
    table = document.add_table(rows=0, cols=3)
    if style:
        table.style = style
    for row in (("Item", "Count", "Price"), ("Desk", "3", "120"), ("Chair", "10", "85")):
        for cell, text in zip(table.add_row().cells, row, strict=True):
            cell.text = text


def _image(document: Any, image: Path) -> None:
    document.add_paragraph("A picture follows.")
    document.add_picture(str(image))
    document.add_paragraph("The picture is above.")


WORD_FILES: dict[str, Callable[[Any, Path], None]] = {
    "headings and text": _plain,
    "lists": _lists,
    "table with borders": lambda document, image: _table(document, image, "Table Grid"),
    "table without borders": lambda document, image: _table(document, image, None),
    "image": _image,
}

PARTS = {
    "classify": classify,
    "summarize": summarize,
    "characters": characters,
    "longest": longest,
    "split": split,
    "convert": convert,
}


def main(names: list[str]) -> int:
    if not names or set(names) - set(PARTS):
        print(f"Choose one or more of: {', '.join(PARTS)}")
        return 2
    RESULTS.mkdir(exist_ok=True)
    for name in names:
        text = json.dumps(PARTS[name](), indent=2, ensure_ascii=False)
        (RESULTS / f"{name}.json").write_text(text + "\n", encoding="utf-8")
        print(f"== {name}\n{text}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
