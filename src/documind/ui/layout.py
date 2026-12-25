"""The Gradio page."""

from collections.abc import Callable, Sequence
from functools import wraps

import gradio as gr

from documind import config
from documind.domain.models import SummaryLength
from documind.ui.handlers import CHARACTERS, Handlers, friendly_message
from documind.ui.theme import LOGO

_FILE_LIMIT = f"{config.MAX_FILE_BYTES // (1024 * 1024)} MB and {config.MAX_PAGES} pages"
_LOCAL_STATUS = '<span class="dm-status">Documents stay on this computer</span>'
_HOSTED_STATUS = '<span class="dm-status dm-public">Public demo</span>'
_HOSTED_NOTE = (
    '<div class="dm-warning"><strong>Do not use private documents here.</strong> Files are '
    "uploaded to Hugging Face's servers and deleted within about an hour.</div>"
)
_FOOTER = f'<div class="dm-footer">Each file can have up to {_FILE_LIMIT}. English only.</div>'
_AI_NOTE = "AI can be wrong. Check important facts against the document."

_UPLOAD = ["dm-box", "dm-upload"]
_OUTPUT = ["dm-box", "dm-output"]

# The two models share one processor, so their requests wait for each other.
_AI_QUEUE = "ai"
_FILE_QUEUE = "files"


def build_page(handlers: Handlers, hosted: bool) -> gr.Blocks:
    """Create the page. ``hosted`` selects the privacy note."""
    # Uploads and results are checked every 10 minutes and deleted after 30.
    with gr.Blocks(title="DocuMind", delete_cache=(600, 1800)) as page:
        gr.HTML(_header(hosted))
        with gr.Tab("Summarize"):
            _summarize_tab(handlers)
        with gr.Tab("Classify"):
            _classify_tab(handlers)
        with gr.Tab("Convert"):
            _convert_tab(handlers)
        with gr.Tab("Merge and split"):
            _merge_and_split_tab(handlers)
        with gr.Tab("Smart Split"):
            _smart_split_tab(handlers)
        gr.HTML(_FOOTER)
    page.queue(max_size=20)
    return page


def _header(hosted: bool) -> str:
    return (
        f'<header class="dm-header"><div class="dm-bar"><div class="dm-brand">{LOGO}'
        "<div><h1>DocuMind</h1><p>AI document workspace</p></div></div>"
        f"{_HOSTED_STATUS if hosted else _LOCAL_STATUS}</div>"
        f"{_HOSTED_NOTE if hosted else ''}</header>"
    )


def _title(title: str, description: str) -> None:
    gr.Markdown(f"## {title}\n{description}", elem_classes="dm-title")


def _cards() -> gr.Row:
    return gr.Row(elem_classes="dm-cards")


def _card(title: str) -> gr.Column:
    """Return a bordered column that starts with a heading."""
    with gr.Column(elem_classes="dm-card", min_width=300) as card:
        gr.Markdown(f"### {title}")
    return card


def _note(text: str) -> None:
    gr.Markdown(text, elem_classes="dm-note")


def _summarize_tab(handlers: Handlers) -> None:
    _title(
        "Summarize a document",
        "Get the main points of a text or file, at the length you choose. Numbers that are not in "
        "the source are pointed out.",
    )
    with _cards():
        with _card("Document"):
            text, file = _text_or_file(
                f"{config.MIN_SUMMARY_WORDS} words to {config.MAX_TEXT_CHARACTERS:,} characters"
            )
            length = gr.Radio(
                [(choice.value.capitalize(), choice.value) for choice in SummaryLength]
                + [("Number of characters", CHARACTERS)],
                value=SummaryLength.MEDIUM.value,
                label="Summary length",
            )
            # No minimum or maximum here: Gradio would check them even while this is hidden.
            characters = gr.Number(
                value=500,
                precision=0,
                label="Characters, counting spaces",
                info=(
                    f"From {config.MIN_SUMMARY_CHARACTERS} to {config.MAX_SUMMARY_CHARACTERS:,}. "
                    "This is a maximum. Most summaries have slightly fewer, in whole sentences."
                ),
                visible=False,
            )
            button = gr.Button("Summarize", variant="primary")
            _note("Speaker notes in slides are included. Long texts can take a few minutes.")
        with _card("Summary"):
            summary = gr.Textbox(
                label="Summary",
                show_label=False,
                placeholder="Your summary will appear here.",
                lines=12,
                buttons=["copy"],
            )
            details = gr.Markdown()
            _note(_AI_NOTE)
    length.change(
        lambda choice: gr.Number(visible=choice == CHARACTERS),
        inputs=length,
        outputs=characters,
        queue=False,
        api_visibility="private",
    )
    _on_click(
        button,
        handlers.summarize,
        [text, file, length, characters],
        [summary, details],
        _AI_QUEUE,
        "summarize",
    )


def _classify_tab(handlers: Handlers) -> None:
    _title(
        "Classify a document",
        "Find out what kind of document you have. Known types: "
        f"{', '.join(config.DOCUMENT_LABELS)}.",
    )
    with _cards():
        with _card("Document"):
            text, file = _text_or_file("Paste the beginning of the document")
            button = gr.Button("Classify", variant="primary")
            _note("Only the beginning of the document is read.")
        with _card("Document type"):
            headline = gr.Markdown("The most likely type will appear here.")
            scores = gr.Label(label="Closest types", show_heading=False, elem_classes="dm-box")
            _note(_AI_NOTE)
    _on_click(button, handlers.classify, [text, file], [headline, scores], _AI_QUEUE, "classify")


def _convert_tab(handlers: Handlers) -> None:
    _title(
        "Convert a document",
        "Turn Word and PowerPoint files into PDF, or a PDF into an editable Word file.",
    )
    with _cards():
        with _card("Document"):
            file = gr.File(
                elem_classes=_UPLOAD,
                label="Word, PowerPoint or PDF file",
                file_types=[".docx", ".pptx", ".pdf"],
            )
            button = gr.Button("Convert", variant="primary")
            _note(
                "PDF to Word keeps the words, but heading and list styles are lost, and tables "
                "without borders can become text."
            )
        with _card("Converted file"):
            result = gr.File(elem_classes=_OUTPUT, label="Ready to download", interactive=False)
    _on_click(button, handlers.convert, [file], [result], _FILE_QUEUE, "convert")


def _merge_and_split_tab(handlers: Handlers) -> None:
    _title("Merge and split PDFs", "Join several PDFs into one, or cut one PDF into parts.")
    with _cards():
        with _card("Merge"):
            files = gr.File(
                elem_classes=_UPLOAD,
                label=f"{config.MIN_MERGE_FILES} to {config.MAX_MERGE_FILES} PDF files",
                file_count="multiple",
                file_types=[".pdf"],
                allow_reordering=True,
            )
            _note("Drag the files to change their order.")
            merge = gr.Button("Merge", variant="primary")
            merged = gr.File(
                elem_classes=_OUTPUT,
                label="Merged PDF",
                interactive=False,
            )
        with _card("Split"):
            file = gr.File(elem_classes=_UPLOAD, label="PDF file", file_types=[".pdf"])
            ranges = gr.Textbox(
                label="Pages",
                info="Each range becomes its own PDF.",
                placeholder="1-3,5,8-10",
                max_length=1000,
            )
            split = gr.Button("Split", variant="primary")
            parts = gr.File(
                elem_classes=_OUTPUT,
                label="New PDFs",
                file_count="multiple",
                interactive=False,
            )
    _on_click(merge, handlers.merge, [files], [merged], _FILE_QUEUE, "merge")
    _on_click(split, handlers.split, [file, ranges], [parts], _FILE_QUEUE, "split")


def _smart_split_tab(handlers: Handlers) -> None:
    def suggest(file: str | None, progress: gr.Progress = gr.Progress()) -> object:  # noqa: B008
        return handlers.suggest(
            file, lambda done, total: progress((done, total), desc="Reading pages", unit="pages")
        )

    _title(
        "Smart Split",
        "Separate a PDF that holds several documents. AI suggests where each one begins, and you "
        "decide before anything is split.",
    )
    with _cards():
        with _card("Step 1: Find the documents"):
            file = gr.File(elem_classes=_UPLOAD, label="Combined PDF", file_types=[".pdf"])
            find = gr.Button("Suggest", variant="primary")
            _note("Allow a few seconds for each page. Scans are not supported.")
        with _card("Step 2: Check and split"):
            table = gr.Dataframe(
                headers=["Pages", "Type", "Confidence", "Unclear pages"],
                label="Suggestion",
                interactive=False,
            )
            ranges = gr.Textbox(
                label="Pages for each new PDF",
                info="Edit the ranges if the suggestion is not right.",
                placeholder="1-3,4-5",
                max_length=1000,
            )
            split = gr.Button("Split", variant="primary")
            parts = gr.File(
                elem_classes=_OUTPUT,
                label="New PDFs",
                file_count="multiple",
                interactive=False,
            )
            _note(
                "AI can be wrong. An unclear page is grouped with the page before it, and two "
                "documents of the same type in a row look like one."
            )
    # A suggestion for one file must never be applied to another.
    file.change(
        lambda: (None, "", None),
        outputs=[table, ranges, parts],
        queue=False,
        api_visibility="private",
    )
    _on_click(find, suggest, [file], [table, ranges], _AI_QUEUE, "suggest")
    _on_click(split, handlers.split, [file, ranges], [parts], _FILE_QUEUE, "smart_split")


def _text_or_file(hint: str) -> tuple[gr.Textbox, gr.File]:
    text = gr.Textbox(label="Text", placeholder=hint, lines=7, max_lines=16)
    file = gr.File(
        elem_classes=_UPLOAD,
        label="Or a PDF, Word or PowerPoint file (used instead of the text)",
        file_types=[".pdf", ".docx", ".pptx"],
    )
    return text, file


def _on_click(
    button: gr.Button,
    action: Callable[..., object],
    inputs: Sequence[gr.components.Component],
    outputs: Sequence[gr.components.Component],
    queue: str,
    name: str,
) -> None:
    """Run an action with its button disabled, and enable it again even after an error."""
    label = button.value
    action_step = button.click(
        lambda: gr.Button("Working…", interactive=False),
        outputs=button,
        queue=False,
        api_visibility="private",
    ).then(
        _with_friendly_errors(action),
        list(inputs),
        list(outputs),
        concurrency_id=queue,
        concurrency_limit=1 if queue == _AI_QUEUE else 2,
        api_name=name,
        api_visibility="undocumented",
    )
    # In Gradio 6.34, a plain "then" step does not run in the browser after an error.
    for finished in (action_step.success, action_step.failure):
        finished(
            lambda: gr.Button(label, interactive=True),
            outputs=button,
            queue=False,
            api_visibility="private",
        )


def _with_friendly_errors(action: Callable[..., object]) -> Callable[..., object]:
    @wraps(action)
    def run(*args: object) -> object:
        try:
            return action(*args)
        except Exception as error:
            raise gr.Error(friendly_message(error), print_exception=False) from None

    return run
