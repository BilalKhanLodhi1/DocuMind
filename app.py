"""Phase 0 placeholder: proves that Gradio serves a page from the container."""

import gradio as gr

with gr.Blocks(title="DocuMind") as demo:
    gr.Markdown("# DocuMind\nPhase 0 check: the page works.")
    name = gr.Textbox(label="Type something")
    result = gr.Textbox(label="Word count")
    gr.Button("Count words").click(
        lambda text: str(len(text.split())), name, result, api_name="count"
    )

if __name__ == "__main__":
    # All interfaces inside the container only. compose.yaml publishes 127.0.0.1.
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False)  # noqa: S104  # nosec B104
