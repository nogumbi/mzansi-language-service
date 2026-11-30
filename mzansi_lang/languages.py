"""The catalogue of languages this service knows about.

Language codes follow ctextcore (ISO 639-1 where one exists, ISO 639-2 for
Sesotho sa Leboa). The support matrix records which ctextcore technologies are
available for which languages, as confirmed against ctextcore 1.0.1.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .domain import Capability


@dataclass(frozen=True, slots=True)
class Language:
    code: str
    name: str


LANGUAGES: tuple[Language, ...] = (
    Language("af", "Afrikaans"),
    Language("nr", "isiNdebele"),
    Language("xh", "isiXhosa"),
    Language("zu", "isiZulu"),
    Language("nso", "Sesotho sa Leboa"),
    Language("st", "Sesotho"),
    Language("tn", "Setswana"),
    Language("ss", "Siswati"),
    Language("ve", "Tshivenda"),
    Language("ts", "Xitsonga"),
    Language("en", "English"),
)

_BY_CODE: Mapping[str, Language] = MappingProxyType({lang.code: lang for lang in LANGUAGES})

SOUTH_AFRICAN_CODES = frozenset({"af", "nr", "xh", "zu", "nso", "st", "tn", "ss", "ve", "ts"})
ALL_CODES = frozenset(_BY_CODE)

# ctextcore ships the tokenisers, POS taggers and entity recognisers for the ten
# South African languages. Its sentence separator and language identifier also
# cover English.
DEFAULT_SUPPORT: Mapping[Capability, frozenset[str]] = MappingProxyType(
    {
        Capability.TOKENISE: SOUTH_AFRICAN_CODES,
        Capability.SENTENCE_SPLIT: ALL_CODES,
        Capability.POS_TAG: SOUTH_AFRICAN_CODES,
        Capability.NER: SOUTH_AFRICAN_CODES,
        Capability.LANGUAGE_ID: ALL_CODES,
    }
)


def get_language(code: str) -> Language | None:
    return _BY_CODE.get(code.strip().lower())


def _normalise_label(label: str) -> str:
    # ctextcore labels Tshivenda with a diacritic ("Tshivenḓa"); compare without it.
    decomposed = unicodedata.normalize("NFKD", label)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(stripped.lower().split())


_BY_LABEL: Mapping[str, Language] = MappingProxyType(
    {_normalise_label(lang.name): lang for lang in LANGUAGES}
)


def language_from_label(label: str) -> Language | None:
    """Map a language name as returned by a language identifier to a Language."""
    return _BY_LABEL.get(_normalise_label(label))
