"""Runs model calls on a ZeroGPU Space, and directly everywhere else.

On ZeroGPU, a function gets a GPU only while it runs, in a separate process. Its
arguments are copied there, so they must be small: pass text, never a model.
"""

from collections.abc import Callable
from functools import wraps

from documind.domain.errors import DocuMindError, ModelError

try:
    import spaces
except ImportError:  # Not on a Hugging Face Space.
    spaces = None


def on_gpu[**P, R](function: Callable[P, R], seconds: int) -> Callable[P, R]:
    """Return the function, prepared to borrow a GPU for up to ``seconds`` per call."""
    if spaces is None:
        return function

    # An error raised in the other process would lose its type, so it is returned instead.
    def attempt(*args: P.args, **kwargs: P.kwargs) -> tuple[R | None, DocuMindError | None]:
        try:
            return function(*args, **kwargs), None
        except DocuMindError as error:
            return None, type(error)(str(error))

    borrowed = spaces.GPU(duration=seconds)(attempt)

    @wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            result, error = borrowed(*args, **kwargs)
        except Exception as failure:
            raise ModelError(
                "The shared GPU is not available. Your free daily quota may be used up. "
                "Sign in to Hugging Face for more, or try again later."
            ) from failure
        if error is not None:
            raise error
        return result  # type: ignore[no-any-return]

    return call
