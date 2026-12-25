"""Converts DOCX and PPTX to PDF with LibreOffice, running without a window."""

import contextlib
import os
import shutil
import signal
import subprocess  # nosec B404
import tempfile
from pathlib import Path
from typing import Literal

from documind.domain.errors import ConversionError

# Written into each job's own profile. Uploaded files are untrusted: do not run macros
# or active content, and do not fetch linked images or templates from the network.
# The tested version ignores such links anyway; this protects against a change in defaults.
_PROFILE = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry"
 xmlns:xs="http://www.w3.org/2001/XMLSchema">
<item oor:path="/org.openoffice.Office.Common/Security/Scripting">
<prop oor:name="BlockUntrustedRefererLinks" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting">
<prop oor:name="DisableMacrosExecution" oor:op="fuse"><value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Security/Scripting">
<prop oor:name="DisableActiveContent" oor:op="fuse"><value>true</value></prop></item>
</oor:items>
"""

_EXPORTS = {"docx": "pdf:writer_pdf_Export", "pptx": "pdf:impress_pdf_Export"}


class LibreOfficeConverter:
    """Implements ``DocumentConverter`` for one kind of file to PDF."""

    def __init__(
        self,
        source_type: Literal["docx", "pptx"],
        program: str = "soffice",
        timeout_seconds: float = 60,
    ) -> None:
        self._source_type = source_type
        self._program = program
        self._timeout = timeout_seconds

    def convert(self, source: Path, output: Path) -> None:
        with tempfile.TemporaryDirectory(prefix="documind-") as folder:
            work = Path(folder)
            # A copy with a fixed name keeps the original safe from any change.
            document = work / f"document.{self._source_type}"
            shutil.copyfile(source, document)
            settings = work / "profile" / "user" / "registrymodifications.xcu"
            settings.parent.mkdir(parents=True)
            settings.write_text(_PROFILE, encoding="utf-8")

            self._run(work, document)

            # LibreOffice can exit with code 0 without converting anything.
            result = work / "document.pdf"
            if not result.is_file():
                raise ConversionError("The file could not be converted to PDF.")
            shutil.move(result, output)

    def _run(self, work: Path, document: Path) -> None:
        command = [
            self._program,
            f"-env:UserInstallation={(work / 'profile').as_uri()}",
            "--headless",
            "--norestore",
            "--convert-to",
            _EXPORTS[self._source_type],
            "--outdir",
            str(work),
            str(document),
        ]
        try:
            # The command is a fixed list with generated paths, and no shell is used.
            process = subprocess.Popen(  # noqa: S603  # nosec B603
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as error:
            raise ConversionError("LibreOffice is not available.") from error
        try:
            code = process.wait(timeout=self._timeout)
        except subprocess.TimeoutExpired as error:
            raise ConversionError("The conversion took too long and was stopped.") from error
        finally:
            _stop_group(process)
        if code != 0:
            raise ConversionError("The file could not be converted to PDF.")


def _stop_group(process: subprocess.Popen[bytes]) -> None:
    """Stop the program and its children. ``soffice`` is a launcher that starts others."""
    with contextlib.suppress(ProcessLookupError):  # Everything has already finished.
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()
