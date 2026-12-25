"""The two Hugging Face models."""

import os
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager

import torch
from huggingface_hub import snapshot_download
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline

from documind import config
from documind.adapters.gpu import on_gpu
from documind.domain.errors import ModelError

# The repositories also hold copies for other frameworks, which are several gigabytes.
_MODEL_FILES = ["*.json", "*.txt", "*.model", "pytorch_model.bin", "model.safetensors"]


class HuggingFaceSummarizer:
    """Implements ``SummarizerModel`` with DistilBART."""

    def __init__(self) -> None:
        def load(folder: str) -> None:
            # A local folder that already holds the pinned revision, so B615 does not apply.
            self._tokenizer = AutoTokenizer.from_pretrained(folder)  # nosec B615
            # This repository has no safetensors file. weights_only refuses to run code
            # hidden in a .bin file.
            self._model = AutoModelForSeq2SeqLM.from_pretrained(  # nosec B615
                folder, weights_only=True, dtype=torch.float32
            ).eval()
            self._model.to(_device())

        with _translated_errors("The summary model could not be loaded."):
            _load_saved_or_download(load, config.SUMMARIZER_MODEL, config.SUMMARIZER_REVISION)
        self._run = on_gpu(self._generate, seconds=20)

    def count_tokens(self, text: str) -> int:
        return len(self._tokenizer(text, verbose=False)["input_ids"])

    def summarize(self, text: str, min_tokens: int, max_tokens: int) -> str:
        return self._run(text, min_tokens, max_tokens)

    def _generate(self, text: str, min_tokens: int, max_tokens: int) -> str:
        with _translated_errors("The summary model failed."), torch.inference_mode():
            inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=1024)
            inputs = inputs.to(self._model.device)
            output = self._model.generate(
                **inputs, min_length=min_tokens, max_length=max_tokens, forced_bos_token_id=0
            )
            return str(self._tokenizer.decode(output[0], skip_special_tokens=True))


class HuggingFaceClassifier:
    """Implements ``ClassifierModel`` with a zero-shot DeBERTa model.

    Only the start of a text is read (``config.CLASSIFIER_TOKENS``).
    """

    def __init__(self) -> None:
        def load(folder: str) -> None:
            # The weights are stored as float16, which is meant for GPUs.
            self._pipeline = pipeline(
                "zero-shot-classification",
                model=folder,
                dtype=torch.float32,
                device=_device(),
            )

        with _translated_errors("The classification model could not be loaded."):
            _load_saved_or_download(load, config.CLASSIFIER_MODEL, config.CLASSIFIER_REVISION)
        self._run = on_gpu(self._score, seconds=15)

    def classify(self, text: str, labels: Sequence[str]) -> Mapping[str, float]:
        return self._run(text, labels)

    def _score(self, text: str, labels: Sequence[str]) -> Mapping[str, float]:
        with _translated_errors("The classification model failed."), torch.inference_mode():
            result = self._pipeline(
                self._start_of(text),
                list(labels),
                hypothesis_template="This document is a {}.",
            )
            return dict(zip(result["labels"], result["scores"], strict=True))

    def _start_of(self, text: str) -> str:
        offsets = self._pipeline.tokenizer(
            text,
            add_special_tokens=False,
            truncation=True,
            max_length=config.CLASSIFIER_TOKENS,
            return_offsets_mapping=True,
        )["offset_mapping"]
        return text[: offsets[-1][1]] if offsets else text


def _load_saved_or_download(load: Callable[[str], None], name: str, revision: str) -> None:
    """Load a model from this computer, and use the network only if files are missing.

    A pinned revision never changes, so asking for updates would only delay an offline start.
    """
    try:
        load(snapshot_download(name, revision=revision, local_files_only=True))
    except OSError:  # Never downloaded, or a download was interrupted.
        load(snapshot_download(name, revision=revision, allow_patterns=_MODEL_FILES))


def _device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    # One thread per real core. Using both threads of each core was measured to be slower.
    torch.set_num_threads(max(2, (os.cpu_count() or 2) // 2))
    return "cpu"


@contextmanager
def _translated_errors(message: str) -> Iterator[None]:
    try:
        yield
    except Exception as error:  # Model libraries raise many types; none should escape.
        raise ModelError(message) from error
