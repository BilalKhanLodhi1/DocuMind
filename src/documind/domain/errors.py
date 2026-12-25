"""Every error DocuMind raises on purpose.

Messages are written for the user, so the interface can show them unchanged.
They must never contain document text or file system paths.
"""


class DocuMindError(Exception):
    """Base class for all expected errors."""


class ValidationError(DocuMindError):
    """The user's input breaks a rule."""


class EmptyInputError(ValidationError):
    """Nothing was provided."""


class InputTooShortError(ValidationError):
    """There is not enough text to work with."""


class InputTooLongError(ValidationError):
    """The input is over a size limit."""


class UnsupportedLanguageError(ValidationError):
    """The text is not in a supported language."""


class UnsupportedFileError(ValidationError):
    """The file is not a type we accept, or contains something we refuse."""


class InvalidPageRangeError(ValidationError):
    """The page ranges are malformed or outside the document."""


class DocumentError(DocuMindError):
    """The file has the right type but cannot be used."""


class CorruptDocumentError(DocumentError):
    """The file is damaged."""


class EncryptedDocumentError(DocumentError):
    """The file is password-protected."""


class NoExtractableTextError(DocumentError):
    """The file has no readable text, for example a scanned PDF."""


class ConversionError(DocuMindError):
    """A document could not be converted."""


class ModelError(DocuMindError):
    """An AI model failed or returned something unusable."""
