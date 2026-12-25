"""The two Hugging Face models."""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline

from documind import config
from documind.domain.errors import ModelError


class HuggingFaceSummarizer:
    """Implements ``SummarizerModel`` with DistilBART."""

    def __init__(self) -> None:
        name, revision = config.SUMMARIZER_MODEL, config.SUMMARIZER_REVISION
        with _translated_errors("The summary model could not be loaded."):
            self._tokenizer = AutoTokenizer.from_pretrained(name, revision=revision)
            # This repository has no safetensors file. weights_only refuses to run code
            # hidden in a .bin file.
            self._model = AutoModelForSeq2SeqLM.from_pretrained(
                name, revision=revision, weights_only=True, dtype=torch.float32
            ).eval()

    def count_tokens(self, text: str) -> int:
        return len(self._tokenizer(text, verbose=False)["input_ids"])

    def summarize(self, text: str, min_tokens: int, max_tokens: int) -> str:
        with _translated_errors("The summary model failed."), torch.inference_mode():
            inputs = self._tokenizer(text, return_tensors="pt", truncation=True, max_length=1024)
            output = self._model.generate(
                **inputs, min_length=min_tokens, max_length=max_tokens, forced_bos_token_id=0
            )
            return str(self._tokenizer.decode(output[0], skip_special_tokens=True))


class HuggingFaceClassifier:
    """Implements ``ClassifierModel`` with a zero-shot DeBERTa model.

    Only the start of a text is read (``config.CLASSIFIER_TOKENS``).
    """

    def __init__(self) -> None:
        with _translated_errors("The classification model could not be loaded."):
            # The weights are stored as float16, which is meant for GPUs.
            self._pipeline = pipeline(
                "zero-shot-classification",
                model=config.CLASSIFIER_MODEL,
                revision=config.CLASSIFIER_REVISION,
                dtype=torch.float32,
                device="cpu",
            )

    def classify(self, text: str, labels: Sequence[str]) -> Mapping[str, float]:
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


@contextmanager
def _translated_errors(message: str) -> Iterator[None]:
    try:
        yield
    except Exception as error:  # Model libraries raise many types; none should escape.
        raise ModelError(message) from error
