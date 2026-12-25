"""Recognises the language of a text with langdetect."""

from langdetect import DetectorFactory, LangDetectException, detect

# langdetect samples at random. A fixed seed gives the same answer every time.
DetectorFactory.seed = 0


class LangdetectDetector:
    """Implements ``LanguageDetector``."""

    def detect(self, text: str) -> str:
        try:
            return str(detect(text))
        except LangDetectException:  # For example, a text with only numbers.
            return "unknown"
