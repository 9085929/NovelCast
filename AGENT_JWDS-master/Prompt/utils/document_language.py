"""Language rules shared by document parsing, prompt generation and speech."""

from contextvars import ContextVar
from functools import wraps
from inspect import signature
import re
import unicodedata


HAN_CHARACTERS = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]")
OUTPUT_LANGUAGE = ContextVar("novelcast_output_language", default="zh")
ENGLISH_REQUIREMENT = """
Output language for this source is English. Write generated summaries, narrative
prose, dialogue, and narration in natural English, even if the instructions and
examples are in Chinese. Keep character and place names as used in the English
source. Keep the required JSON keys and schema exactly as specified. Preserve
fixed machine-readable values in the schema (such as 旁白 for the narrator role,
通过 and 需修改 for review decisions, and the specified Chinese voice attributes).
Write every line that will be read aloud (对白, 旁白, 内容) in English.
"""


def detect_document_language(text):
    """Pick the dominant writing system in a Chinese or English document."""
    text = unicodedata.normalize("NFKC", text or "")
    han_count = len(HAN_CHARACTERS.findall(text))
    latin_count = sum(
        letter.isalpha() and unicodedata.name(letter, "").startswith("LATIN ")
        for letter in text
    )
    # Chinese generally uses fewer characters than English for the same prose.
    return "en" if latin_count > 2 * han_count else "zh"


def use_document_language(function):
    """Keep the rule scoped to one workflow call and its model requests."""
    source_name = next(iter(signature(function).parameters))

    @wraps(function)
    def wrapped(*args, **kwargs):
        source = args[0] if args else kwargs[source_name]
        token = OUTPUT_LANGUAGE.set(detect_document_language(source))
        try:
            return function(*args, **kwargs)
        finally:
            OUTPUT_LANGUAGE.reset(token)
    return wrapped


def with_language_requirement(system_text):
    if OUTPUT_LANGUAGE.get() == "en":
        return (system_text or "") + "\n\n" + ENGLISH_REQUIREMENT
    return system_text
