"""Runs the PDF and conversion services with the real tools."""

import hashlib
import subprocess
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

docx = pytest.importorskip("docx")
pptx = pytest.importorskip("pptx")
pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("pdf2docx")

from docx.opc.constants import RELATIONSHIP_TYPE  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402

from documind.adapters.libreoffice_converter import LibreOfficeConverter  # noqa: E402
from documind.adapters.pdf2docx_converter import Pdf2DocxConverter  # noqa: E402
from documind.adapters.pypdf_editor import PypdfEditor  # noqa: E402
from documind.domain.errors import (  # noqa: E402
    ConversionError,
    CorruptDocumentError,
    EncryptedDocumentError,
)
from documind.services.conversion import ConversionService  # noqa: E402
from documind.services.pdf_tools import PdfTools  # noqa: E402

pytestmark = pytest.mark.integration

tools = PdfTools(PypdfEditor())
service = ConversionService(
    LibreOfficeConverter("docx"), LibreOfficeConverter("pptx"), Pdf2DocxConverter(), PypdfEditor()
)


def make_pdf(path: Path, *pages: str, password: str = "") -> Path:
    with pymupdf.open() as document:
        for text in pages:
            document.new_page().insert_text((72, 72), text)
        if password:
            document.save(
                path, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw=password
            )
        else:
            document.save(path)
    return path


def page_texts(path: Path) -> list[str]:
    with pymupdf.open(path) as document:
        return [page.get_text().strip() for page in document]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_merge_then_split_real_pdfs(tmp_path: Path) -> None:
    first = make_pdf(tmp_path / "1.pdf", "alpha", "beta")
    second = make_pdf(tmp_path / "2.pdf", "gamma")
    before = digest(first)
    merged = tmp_path / "merged.pdf"
    tools.merge([second, first], merged)
    assert page_texts(merged) == ["gamma", "alpha", "beta"]
    parts = tools.split(merged, "2-3,1", tmp_path)
    assert [page_texts(part) for part in parts] == [["alpha", "beta"], ["gamma"]]
    assert digest(first) == before


def test_encrypted_pdf_is_refused(tmp_path: Path) -> None:
    locked = make_pdf(tmp_path / "locked.pdf", "secret", password="pw")  # noqa: S106
    with pytest.raises(EncryptedDocumentError):
        tools.split(locked, "1", tmp_path)
    with pytest.raises(EncryptedDocumentError):
        service.to_word(locked, tmp_path / "out.docx")


@pytest.mark.parametrize("content", [b"%PDF-1.7\n", b"%PDF-1.7\n" + b"\x00garbage " * 200])
def test_corrupt_pdf_is_refused(tmp_path: Path, content: bytes) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(content)
    with pytest.raises(CorruptDocumentError):
        tools.split(broken, "1", tmp_path)


def test_word_to_pdf(tmp_path: Path) -> None:
    source = tmp_path / "in.docx"
    document = docx.Document()
    document.add_heading("Quarterly report", level=1)
    document.add_paragraph("Revenue grew by 12 percent.")
    document.add_page_break()
    document.add_paragraph("Second page.")
    document.save(source)
    before = digest(source)
    output = tmp_path / "out.pdf"
    service.to_pdf(source, output)
    first, second = page_texts(output)
    assert "Revenue grew by 12 percent." in first
    assert "Second page." in second
    assert digest(source) == before
    assert sorted(path.name for path in tmp_path.iterdir()) == ["in.docx", "out.pdf"]


def test_pdf_to_word_keeps_every_page(tmp_path: Path) -> None:
    source = make_pdf(tmp_path / "in.pdf", "First page.", "Second page.", "Third page.")
    before = digest(source)
    output = tmp_path / "out.docx"
    service.to_word(source, output)
    text = "\n".join(paragraph.text for paragraph in docx.Document(str(output)).paragraphs)
    assert all(f"{word} page." in text for word in ("First", "Second", "Third"))
    assert digest(source) == before


def test_a_page_that_fails_is_not_skipped(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from pdf2docx.page.Page import Page

    original = Page.parse

    def fail_on_second(self: object, **settings: object) -> object:
        if self.id == 1:  # type: ignore[attr-defined]
            raise RuntimeError("cannot parse")
        return original(self, **settings)

    monkeypatch.setattr(Page, "parse", fail_on_second)
    source = make_pdf(tmp_path / "in.pdf", "One.", "Two.", "Three.")
    with pytest.raises(ConversionError):
        service.to_word(source, tmp_path / "out.docx")


def fake_program(folder: Path, script: str) -> LibreOfficeConverter:
    program = folder / "soffice"
    program.write_text(f"#!/bin/sh\n{script}\n")
    program.chmod(0o755)
    return LibreOfficeConverter("docx", str(program), timeout_seconds=1)


def test_timeout_also_stops_child_processes(tmp_path: Path) -> None:
    source = tmp_path / "in.docx"
    source.write_bytes(b"any")
    marker = tmp_path / "child-survived"
    converter = fake_program(tmp_path, f"(sleep 2; touch '{marker}') & sleep 30")
    start = time.monotonic()
    with pytest.raises(ConversionError, match="too long"):
        converter.convert(source, tmp_path / "out.pdf")
    assert time.monotonic() - start < 2
    time.sleep(1.5)
    assert not marker.exists()


@pytest.mark.parametrize("script", ["exit 0", "exit 1"], ids=["silent failure", "error code"])
def test_libreoffice_failure_is_reported(tmp_path: Path, script: str) -> None:
    source = tmp_path / "in.docx"
    source.write_bytes(b"any")
    with pytest.raises(ConversionError, match="could not be converted"):
        fake_program(tmp_path, script).convert(source, tmp_path / "out.pdf")


def test_missing_libreoffice_is_reported(tmp_path: Path) -> None:
    source = tmp_path / "in.docx"
    source.write_bytes(b"any")
    with pytest.raises(ConversionError, match="not available"):
        LibreOfficeConverter("docx", str(tmp_path / "missing")).convert(
            source, tmp_path / "out.pdf"
        )


@pytest.fixture
def web_server() -> Iterator[tuple[str, list[str]]]:
    """A local server that records every request."""
    requests: list[str] = []

    class Recorder(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            requests.append(self.path)
            self.send_error(404)

        do_HEAD = do_OPTIONS = do_PROPFIND = do_GET

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Recorder)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", requests
    server.shutdown()
    server.server_close()


def add_remote_image(document: object, url: str) -> None:
    part = document.part  # type: ignore[attr-defined]
    link = part.relate_to(f"{url}/image.png", RELATIONSHIP_TYPE.IMAGE, is_external=True)
    paragraph = document.add_paragraph("Before the image.")  # type: ignore[attr-defined]
    names = "http://schemas.openxmlformats.org"
    paragraph.add_run()._r.append(
        parse_xml(
            f'<w:drawing xmlns:w="{names}/wordprocessingml/2006/main"'
            f' xmlns:wp="{names}/drawingml/2006/wordprocessingDrawing"'
            f' xmlns:a="{names}/drawingml/2006/main"'
            f' xmlns:pic="{names}/drawingml/2006/picture"'
            f' xmlns:r="{names}/officeDocument/2006/relationships">'
            '<wp:inline><wp:extent cx="900000" cy="900000"/><wp:docPr id="1" name="x"/>'
            f'<a:graphic><a:graphicData uri="{names}/drawingml/2006/picture"><pic:pic>'
            '<pic:nvPicPr><pic:cNvPr id="1" name="x"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:link="{link}"/><a:stretch><a:fillRect/></a:stretch>'
            '</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
            '<a:ext cx="900000" cy="900000"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/>'
            "</a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline>"
            "</w:drawing>"
        )
    )


def add_remote_template(document: object, url: str) -> None:
    settings = document.part._settings_part  # type: ignore[attr-defined]
    names = "http://schemas.openxmlformats.org"
    kind = f"{names}/officeDocument/2006/relationships/attachedTemplate"
    link = settings.relate_to(f"{url}/template.dotx", kind, is_external=True)
    settings.element.insert(
        0,
        parse_xml(
            f'<w:attachedTemplate xmlns:w="{names}/wordprocessingml/2006/main"'
            f' xmlns:r="{names}/officeDocument/2006/relationships" r:id="{link}"/>'
        ),
    )


def test_word_file_cannot_make_the_server_fetch_a_url(
    tmp_path: Path, web_server: tuple[str, list[str]]
) -> None:
    """LibreOffice 26.8 already ignores these links with its default settings.

    Our profile blocks them as a second layer, and this test guards future upgrades.
    """
    url, requests = web_server
    document = docx.Document()
    add_remote_image(document, url)
    add_remote_template(document, url)
    source = tmp_path / "remote.docx"
    document.save(source)
    service.to_pdf(source, tmp_path / "remote.pdf")
    assert "Before the image." in page_texts(tmp_path / "remote.pdf")[0]
    assert requests == []


def test_the_web_server_would_notice_libreoffice(
    tmp_path: Path, web_server: tuple[str, list[str]]
) -> None:
    """Control for the test above: LibreOffice can reach the server when told to."""
    url, requests = web_server
    command = ["soffice", f"-env:UserInstallation={(tmp_path / 'profile').as_uri()}", "--headless"]
    command += ["--convert-to", "pdf", "--outdir", str(tmp_path), f"{url}/direct.docx"]
    subprocess.run(command, capture_output=True, timeout=60, check=False)  # noqa: S603
    assert "/direct.docx" in requests


def test_powerpoint_becomes_one_page_per_slide(tmp_path: Path) -> None:
    presentation = pptx.Presentation()
    for title in ("First slide", "Second slide"):
        slide = presentation.slides.add_slide(presentation.slide_layouts[5])
        slide.shapes.title.text = title
    source = tmp_path / "in.pptx"
    presentation.save(source)
    before = digest(source)
    output = service.convert(source, tmp_path)
    assert page_texts(output) == ["First slide", "Second slide"]
    assert digest(source) == before


def test_powerpoint_file_cannot_make_the_server_fetch_a_url(
    tmp_path: Path, web_server: tuple[str, list[str]]
) -> None:
    url, requests = web_server
    presentation = pptx.Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[5])
    slide.shapes.title.text = "With a remote image"
    image = tmp_path / "dot.png"
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 9, 9))
    pixels.clear_with(90)
    pixels.save(image)
    blip = slide.shapes.add_picture(str(image), 0, 0)._element.find(".//" + qn("a:blip"))
    del blip.attrib[qn("r:embed")]
    link = slide.part.relate_to(f"{url}/image.png", RELATIONSHIP_TYPE.IMAGE, is_external=True)
    blip.set(qn("r:link"), link)
    source = tmp_path / "remote.pptx"
    presentation.save(source)
    output = service.convert(source, tmp_path)
    assert "With a remote image" in page_texts(output)[0]
    assert requests == []
