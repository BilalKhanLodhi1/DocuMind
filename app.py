"""Starts DocuMind. This is the only place that chooses the real tools."""

import logging
import os
import sys
from pathlib import Path

# These must be set before the libraries are imported. The Dockerfile sets them too, but a
# Hugging Face Space does not use it.
os.environ.setdefault("DISABLE_SAFETENSORS_CONVERSION", "1")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Import first: on a Space this loads ZeroGPU support, which must come before torch.
import documind.adapters.gpu  # noqa: F401, I001
import gradio as gr

from documind import config
from documind.adapters.hf_models import HuggingFaceClassifier, HuggingFaceSummarizer
from documind.adapters.language_detector import LangdetectDetector
from documind.adapters.libreoffice_converter import LibreOfficeConverter
from documind.adapters.pdf2docx_converter import Pdf2DocxConverter
from documind.adapters.pypdf_editor import PypdfEditor
from documind.adapters.text_extractor import FileTextExtractor
from documind.services.classification import ClassificationService
from documind.services.conversion import ConversionService
from documind.services.pdf_tools import PdfTools
from documind.services.smart_split import SmartSplitService
from documind.services.summarization import SummarizationService
from documind.ui.handlers import Handlers
from documind.ui.layout import build_page


def create_page() -> gr.Blocks:
    """Load the models and connect every part."""
    extractor = FileTextExtractor()
    editor = PypdfEditor()
    types = ClassificationService(HuggingFaceClassifier(), extractor)
    handlers = Handlers(
        SummarizationService(HuggingFaceSummarizer(), LangdetectDetector(), extractor),
        types,
        ConversionService(
            LibreOfficeConverter("docx"),
            LibreOfficeConverter("pptx"),
            Pdf2DocxConverter(),
            editor,
        ),
        PdfTools(editor),
        SmartSplitService(types, extractor),
    )
    return build_page(handlers, hosted="SPACE_ID" in os.environ)


if __name__ == "__main__":
    # pdf2docx turns on detailed logging for every library. Keep only warnings and errors.
    logging.getLogger().setLevel(logging.WARNING)
    create_page().launch(
        # All interfaces inside the container only. compose.yaml publishes 127.0.0.1.
        server_name="0.0.0.0",  # noqa: S104  # nosec B104
        server_port=7860,
        share=False,
        ssr_mode=False,
        max_file_size=config.MAX_FILE_BYTES,
        footer_links=[],
        theme=gr.themes.Default(primary_hue="blue", font=["system-ui", "sans-serif"]),
    )
