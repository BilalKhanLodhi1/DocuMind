from collections.abc import Callable
from types import SimpleNamespace

import pytest

from documind.adapters import gpu
from documind.domain.errors import ConversionError, ModelError


def fake_spaces(fails: bool = False) -> SimpleNamespace:
    """Imitate the ``spaces`` package. The real one only works on Hugging Face."""

    def borrow(duration: int) -> Callable[[Callable[..., object]], Callable[..., object]]:
        def decorate(task: Callable[..., object]) -> Callable[..., object]:
            def run(*args: object) -> object:
                if fails:
                    raise RuntimeError("quota exceeded")
                return task(*args)

            return run

        return decorate

    return SimpleNamespace(GPU=borrow)


def fail(text: str) -> str:
    raise ConversionError(text)


def test_outside_a_space_the_function_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu, "spaces", None)
    assert gpu.on_gpu(fail, seconds=5) is fail


def test_on_a_space_results_and_errors_pass_through(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu, "spaces", fake_spaces())
    assert gpu.on_gpu(str.upper, seconds=5)("text") == "TEXT"
    with pytest.raises(ConversionError, match="own message"):
        gpu.on_gpu(fail, seconds=5)("own message")


def test_a_missing_gpu_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu, "spaces", fake_spaces(fails=True))
    with pytest.raises(ModelError, match="quota"):
        gpu.on_gpu(str.upper, seconds=5)("text")
