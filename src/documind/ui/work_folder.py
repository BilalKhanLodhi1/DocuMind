"""Temporary folders for the files a request creates."""

import shutil
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def work_folder(keep_seconds: float = 60) -> Iterator[Path]:
    """Create a private folder for one request, and always delete it.

    After success it is kept for a moment, because Gradio copies the results to its own
    cache after the request returns. After an error it is deleted at once.
    """
    folder = Path(tempfile.mkdtemp(prefix="documind-"))
    try:
        yield folder
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    timer = threading.Timer(keep_seconds, shutil.rmtree, (folder,), {"ignore_errors": True})
    timer.daemon = True
    timer.start()
