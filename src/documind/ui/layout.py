"""The Gradio page."""

from collections.abc import Callable, Sequence
from functools import wraps

import gradio as gr

from documind import config
from documind.domain.models import SummaryLength
from documind.ui.handlers import CHARACTERS, Handlers, friendly_message

_FILE_LIMIT = f"{config.MAX_FILE_BYTES // (1024 * 1024)} MB and {config.MAX_PAGES} pages"
_INTRO = "# DocuMind\nSummarize, recognise, convert, merge and split documents. English only."
_LOCAL_NOTE = "Your documents stay on this computer."
_HOSTED_NOTE = (
    "⚠️ **This is a public demo.** Files are uploaded to Hugging Face's servers and deleted "
    "within about an hour. Do not use private documents here."
)
_AI_NOTE = "AI can be wrong. Check important facts against the document."

# The two models share one processor, so their requests wait for each other.
_AI_QUEUE = "ai"
_FILE_QUEUE = "files"


def build_page(handlers: Handlers, hosted: bool) -> gr.Blocks:
    """Create the page. ``hosted`` selects the privacy note."""
    # Uploads and results are checked every 10 minutes and deleted after 30.
    with gr.Blocks(title="DocuMind", delete_cache=(600, 1800)) as page:
        gr.Markdown(f"{_INTRO}\n\n{_HOSTED_NOTE if hosted else _LOCAL_NOTE}")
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
    page.queue(max_size=20)
    return page


def _summarize_tab(handlers: Handlers) -> None:
    gr.Markdown(
        f"Paste {config.MIN_SUMMARY_WORDS} words to {config.MAX_TEXT_CHARACTERS:,} characters, "
        f"or add a PDF, Word or PowerPoint file (up to {_FILE_LIMIT}). Speaker notes are "
        "included. Long texts can take a few minutes."
    )
    with gr.Row():
        with gr.Column():
            text, file = _text_or_file()
            length = gr.Radio(
                [(choice.value.capitalize(), choice.value) for choice in SummaryLength]
                + [("Number of characters", CHARACTERS)],
                value=SummaryLength.MEDIUM.value,
                label="Length",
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
        with gr.Column():
            summary = gr.Textbox(label="Summary", lines=10, buttons=["copy"])
            details = gr.Markdown()
            gr.Markdown(_AI_NOTE)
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
    gr.Markdown(
        f"Recognises: {', '.join(config.DOCUMENT_LABELS)}. Only the beginning is read. "
        f"Files up to {_FILE_LIMIT}."
    )
    with gr.Row():
        with gr.Column():
            text, file = _text_or_file()
            button = gr.Button("Classify", variant="primary")
        with gr.Column():
            headline = gr.Markdown()
            scores = gr.Label(label="Closest types", show_heading=False)
            gr.Markdown(_AI_NOTE)
    _on_click(button, handlers.classify, [text, file], [headline, scores], _AI_QUEUE, "classify")


def _convert_tab(handlers: Handlers) -> None:
    gr.Markdown(
        f"Word and PowerPoint become PDF, and PDF becomes Word (up to {_FILE_LIMIT}). PDF to "
        "Word keeps the words, but heading and list styles are lost, and tables without borders "
        "can become text."
    )
    with gr.Row():
        with gr.Column():
            file = gr.File(
                label="Word, PowerPoint or PDF file", file_types=[".docx", ".pptx", ".pdf"]
            )
            button = gr.Button("Convert", variant="primary")
        result = gr.File(label="Converted file", interactive=False)
    _on_click(button, handlers.convert, [file], [result], _FILE_QUEUE, "convert")


def _merge_and_split_tab(handlers: Handlers) -> None:
    gr.Markdown(
        f"### Merge\n{config.MIN_MERGE_FILES} to {config.MAX_MERGE_FILES} PDFs, each up to "
        f"{_FILE_LIMIT}. Drag the files to change their order."
    )
    with gr.Row():
        with gr.Column():
            files = gr.File(
                label="PDF files",
                file_count="multiple",
                file_types=[".pdf"],
                allow_reordering=True,
            )
            merge = gr.Button("Merge", variant="primary")
        merged = gr.File(label="Merged PDF", interactive=False)
    _on_click(merge, handlers.merge, [files], [merged], _FILE_QUEUE, "merge")

    gr.Markdown("### Split\nEach range becomes its own PDF.")
    with gr.Row():
        with gr.Column():
            file = gr.File(label="PDF file", file_types=[".pdf"])
            ranges = gr.Textbox(label="Pages", placeholder="1-3,5,8-10", max_length=1000)
            split = gr.Button("Split", variant="primary")
        parts = gr.File(label="New PDFs", file_count="multiple", interactive=False)
    _on_click(split, handlers.split, [file, ranges], [parts], _FILE_QUEUE, "split")


def _smart_split_tab(handlers: Handlers) -> None:
    def suggest(file: str | None, progress: gr.Progress = gr.Progress()) -> object:  # noqa: B008
        return handlers.suggest(
            file, lambda done, total: progress((done, total), desc="Reading pages", unit="pages")
        )

    gr.Markdown(
        "Finds where one document ends and the next begins in a PDF that holds several (up to "
        f"{_FILE_LIMIT}). Allow a few seconds for each page. Scans are not supported.\n\n"
        "Check the suggestion before you split. An unclear page is grouped with the page before "
        "it, and two documents of the same type in a row look like one."
    )
    with gr.Row():
        with gr.Column():
            file = gr.File(label="Combined PDF", file_types=[".pdf"])
            find = gr.Button("1. Suggest", variant="primary")
        with gr.Column():
            table = gr.Dataframe(
                headers=["Pages", "Type", "Confidence", "Unclear pages"],
                label="Suggestion",
                interactive=False,
            )
            ranges = gr.Textbox(
                label="Pages for each new PDF (edit if needed)",
                placeholder="1-3,4-5",
                max_length=1000,
            )
            split = gr.Button("2. Split", variant="primary")
            parts = gr.File(label="New PDFs", file_count="multiple", interactive=False)
            gr.Markdown(_AI_NOTE)
    # A suggestion for one file must never be applied to another.
    file.change(
        lambda: (None, "", None),
        outputs=[table, ranges, parts],
        queue=False,
        api_visibility="private",
    )
    _on_click(find, suggest, [file], [table, ranges], _AI_QUEUE, "suggest")
    _on_click(split, handlers.split, [file, ranges], [parts], _FILE_QUEUE, "smart_split")


def _text_or_file() -> tuple[gr.Textbox, gr.File]:
    text = gr.Textbox(label="Text", lines=8, max_lines=16)
    file = gr.File(
        label="Or a file (used instead of the text)", file_types=[".pdf", ".docx", ".pptx"]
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
