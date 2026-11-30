import pytest

from mzansi_lang.domain import (
    Capability,
    LanguageNotDetectedError,
    UnknownTaskError,
    UnsupportedLanguageError,
    UnsupportedTaskLanguageError,
)
from mzansi_lang.engines import FakeEngine
from mzansi_lang.languages import DEFAULT_SUPPORT
from mzansi_lang.service import LanguageService


@pytest.fixture
def engine():
    return FakeEngine()


@pytest.fixture
def service(engine):
    return LanguageService(engine)


def test_languages_lists_all_eleven_with_full_names(service):
    languages = service.languages()
    assert len(languages) == 11
    names = {s.language.code: s.language.name for s in languages}
    assert names["nso"] == "Sesotho sa Leboa"
    assert names["ve"] == "Tshivenda"
    assert names["en"] == "English"


def test_languages_report_which_tasks_each_supports(service):
    by_code = {s.language.code: s.tasks for s in service.languages()}
    assert by_code["zu"] == ["tokenise", "sentences", "pos", "entities", "language_id"]
    assert by_code["en"] == ["sentences", "language_id"]


def test_tasks_report_their_languages(service):
    pos = next(t for t in service.tasks() if t.name == "pos")
    assert "en" not in pos.languages and "tn" in pos.languages


def test_identify_picks_the_language_with_most_text(service):
    result = service.identify("Ngiyabonga kakhulu bandla futhi ngoba\nDankie")
    assert result.language.code == "zu"
    assert [g.code for g in result.lines] == ["zu", "af"]


def test_identify_returns_none_when_unsure(service):
    result = service.identify("qwerty zxcv")
    assert result.language is None
    assert result.lines[0].name == "Unsure"


def test_analyse_runs_the_requested_tasks_in_order(service, engine):
    result = service.analyse("Sawubona Thabo.", "zu", ["pos", "tokenise", "pos"])
    assert list(result.results) == ["pos", "tokenise"]
    assert [t.text for t in result.results["tokenise"]] == ["Sawubona", "Thabo", "."]
    assert result.results["pos"][1].pos == "NPP"
    assert result.language.code == "zu" and not result.detected
    assert engine.calls == [("tag", "zu"), ("tokenise", "zu")]


def test_analyse_accepts_language_codes_case_insensitively(service):
    assert service.analyse("Molo.", " XH ", ["tokenise"]).language.code == "xh"


def test_analyse_auto_detects_the_language(service, engine):
    result = service.analyse("Ke a leboga thata.", "auto", ["tokenise"])
    assert result.detected and result.language.code == "tn"
    assert engine.calls[0] == ("identify", None)


def test_auto_detect_fails_clearly_when_unsure(service):
    with pytest.raises(LanguageNotDetectedError):
        service.analyse("qwerty", "auto", ["tokenise"])


def test_unknown_language_is_rejected(service):
    with pytest.raises(UnsupportedLanguageError, match="'fr'"):
        service.analyse("Bonjour", "fr", ["tokenise"])


def test_unknown_task_is_rejected_before_any_work(service, engine):
    with pytest.raises(UnknownTaskError):
        service.analyse("Sawubona", "zu", ["tokenise", "stem"])
    assert engine.calls == []


def test_unsupported_task_language_combination_is_rejected(service, engine):
    with pytest.raises(UnsupportedTaskLanguageError, match="'pos'.*English"):
        service.analyse("Hello there.", "en", ["sentences", "pos"])
    assert engine.calls == []


def test_support_comes_from_the_injected_engine():
    support = dict(DEFAULT_SUPPORT) | {Capability.NER: frozenset({"zu"})}
    service = LanguageService(FakeEngine(support=support))
    service.analyse("Ngiyabonga Thabo.", "zu", ["entities"])
    with pytest.raises(UnsupportedTaskLanguageError):
        service.analyse("Ke a leboga Thabo.", "tn", ["entities"])
