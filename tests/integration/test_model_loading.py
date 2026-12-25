"""Checks where model files come from, without loading a real model."""

import pytest

pytest.importorskip("transformers")

from huggingface_hub.errors import LocalEntryNotFoundError

from documind.adapters import hf_models

pytestmark = pytest.mark.integration


class FakeHub:
    """Imitates ``snapshot_download`` and records each call."""

    def __init__(self, saved: bool) -> None:
        self.saved = saved
        self.calls: list[str] = []

    def __call__(self, name: str, revision: str, **options: object) -> str:
        assert revision == "pinned"
        if options.get("local_files_only"):
            self.calls.append("local")
            if not self.saved:
                raise LocalEntryNotFoundError("nothing saved")
            return "saved"
        self.calls.append("download")
        return "downloaded"


@pytest.mark.parametrize(
    ("saved", "complete", "expected"),
    [
        (True, True, ["local"]),
        (False, True, ["local", "download"]),
        (True, False, ["local", "download"]),
    ],
    ids=["saved copy avoids the network", "first start", "interrupted download"],
)
def test_network_is_used_only_when_files_are_missing(
    monkeypatch: pytest.MonkeyPatch, saved: bool, complete: bool, expected: list[str]
) -> None:
    """Regression test for bug 6 in docs/debugging-log.md."""
    hub = FakeHub(saved)
    monkeypatch.setattr(hf_models, "snapshot_download", hub)

    def load(folder: str) -> None:
        if folder == "saved" and not complete:
            raise OSError("missing weights")

    hf_models._load_saved_or_download(load, "model", "pinned")
    assert hub.calls == expected
