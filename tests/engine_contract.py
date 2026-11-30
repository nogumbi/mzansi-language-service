"""A reusable contract every LanguageEngine must satisfy (Liskov substitution).

Subclass ``EngineContract`` and provide an ``engine`` fixture. The same tests
run against ``FakeEngine`` (fast unit tests) and ``CtextcoreEngine``
(integration tests), which shows the two are interchangeable.
"""

from __future__ import annotations

import pytest

from mzansi_lang.domain import Capability, Entity, LanguageGuess, Sentence, Token
from mzansi_lang.engines.base import (
    CapabilityProvider,
    EntityRecogniser,
    LanguageEngine,
    LanguageIdentifier,
    PosTagger,
    SentenceSplitter,
    Tokeniser,
)
from mzansi_lang.languages import ALL_CODES

ZULU = "UNelson Mandela wazalelwa eMvezo. Wayengumongameli waseNingizimu Afrika."
TWO_LINES = "Ngiyabonga kakhulu.\n\nKe a leboga thata, mme ke a go rata."


class EngineContract:
    supports_ner = True

    @pytest.fixture
    def engine(self) -> LanguageEngine:  # pragma: no cover - overridden
        raise NotImplementedError

    def test_is_a_language_engine_with_every_protocol(self, engine):
        assert isinstance(engine, LanguageEngine)
        for protocol in (
            Tokeniser,
            SentenceSplitter,
            PosTagger,
            EntityRecogniser,
            LanguageIdentifier,
            CapabilityProvider,
        ):
            assert isinstance(engine, protocol)

    def test_supported_languages_are_known_codes(self, engine):
        for capability in Capability:
            assert engine.supported_languages(capability) <= ALL_CODES
        assert "zu" in engine.supported_languages(Capability.TOKENISE)

    def test_tokens_have_offsets_into_the_original_text(self, engine):
        tokens = engine.tokenise(ZULU, "zu")
        assert tokens and all(isinstance(t, Token) for t in tokens)
        assert [ZULU[t.start : t.end] for t in tokens] == [t.text for t in tokens]
        assert tokens[0].text == "UNelson"
        assert [t.start for t in tokens] == sorted(t.start for t in tokens)

    def test_sentences_have_offsets_into_the_original_text(self, engine):
        sentences = engine.split_sentences(ZULU, "zu")
        assert len(sentences) == 2
        assert all(isinstance(s, Sentence) for s in sentences)
        assert [ZULU[s.start : s.end] for s in sentences] == [s.text for s in sentences]
        assert sentences[0].text.startswith("UNelson")

    def test_tagging_returns_a_tag_for_every_token(self, engine):
        tokens = engine.tag(ZULU, "zu")
        assert tokens and all(t.pos for t in tokens)
        assert [ZULU[t.start : t.end] for t in tokens] == [t.text for t in tokens]

    def test_entities_are_spans_of_the_original_text(self, engine):
        if not self.supports_ner:
            pytest.skip("Named entity recognition is not available on this platform.")
        entities = engine.recognise_entities(ZULU, "zu")
        assert all(isinstance(e, Entity) for e in entities)
        assert all(ZULU[e.start : e.end] == e.text and e.label for e in entities)

    def test_identify_returns_one_guess_per_non_empty_line(self, engine):
        guesses = engine.identify(TWO_LINES)
        assert len(guesses) == 2
        assert all(isinstance(g, LanguageGuess) for g in guesses)
        assert guesses[0].text == "Ngiyabonga kakhulu."
        assert all(g.code is None or g.code in ALL_CODES for g in guesses)
