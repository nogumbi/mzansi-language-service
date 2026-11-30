"""Unit tests for the ctextcore adapter, model cache and Java check.

These use JSON recorded from real ctextcore 1.0.1 runs and a stub CCore, so
they need neither Java nor model downloads.
"""

import pytest

from mzansi_lang.domain import EngineError, JavaNotAvailableError
from mzansi_lang.engines import ctextcore_parser as parser
from mzansi_lang.engines.ctextcore_engine import CtextcoreEngine
from mzansi_lang.engines.java import JavaInfo, check_java, parse_java_major_version
from mzansi_lang.engines.model_cache import ModelCache

TEXT = "UNelson Mandela wazalelwa eMvezo. Wayengumongameli.\nSiyabonga kakhulu."


def _tok(start, end, text, **extra):
    return {"start_char": start, "end_char": end, "text": text, **extra}


# Recorded shape: first line has two sentences (``sent`` is a list), the second
# line has one (``sent`` is a dict). Offsets restart on each line.
POS_PAYLOAD = [
    {
        "doc": {
            "p": [
                {
                    "lid": "NONE",
                    "sent": [
                        {
                            "tokens": [
                                _tok(0, 7, "UNelson", pos="N01a", ner="B-PERS"),
                                _tok(8, 15, "Mandela", pos="NPP", ner="I-PERS"),
                                _tok(16, 25, "wazalelwa", pos="V", ner="OUT"),
                                _tok(26, 32, "eMvezo", pos="NLOC", ner="B-LOC"),
                                _tok(32, 33, ".", pos="PUNC", ner="OUT"),
                            ]
                        },
                        {
                            "tokens": [
                                _tok(34, 50, "Wayengumongameli", pos="POSS01", ner="OUT"),
                                _tok(50, 51, ".", pos="PUNC", ner="OUT"),
                            ]
                        },
                    ],
                },
                {
                    "lid": "NONE",
                    "sent": {
                        "tokens": [
                            _tok(0, 9, "Siyabonga", pos="V", ner="OUT"),
                            _tok(10, 17, "kakhulu", pos="ADV", ner="OUT"),
                            _tok(17, 18, ".", pos="PUNC", ner="OUT"),
                        ]
                    },
                },
            ]
        }
    }
]

SINGLE_TOKEN_PAYLOAD = [
    {"doc": {"p": {"sent": {"tokens": _tok(0, 8, "Sawubona", pos="V")}}}}
]


class StubCore:
    """Stands in for ctextcore.core.CCore."""

    def __init__(self, payload=POS_PAYLOAD, installed=None, error=None):
        self.payload = payload
        self.installed = installed if installed is not None else {"tok": ["zu"], "sent": ["zu"]}
        self.error = error
        self.downloads = []
        self.processed = []

    def list_available_techs(self):
        return self.installed

    def download_model(self, tech, language):
        self.downloads.append((tech, language))
        self.installed.setdefault(tech, []).append(language)

    def process_text(self, text, language, tech, output_format):
        if self.error:
            raise self.error
        self.processed.append((tech, language, output_format))
        return self.payload


def make_engine(core):
    return CtextcoreEngine(core_factory=lambda: core, java_check=lambda: JavaInfo("java", 17))


# Parser ---------------------------------------------------------------------


def test_parser_gives_absolute_offsets_across_lines_and_sentences():
    tokens = parser.parse_tokens(TEXT, POS_PAYLOAD, tag_key="pos")
    assert [TEXT[t.start : t.end] for t in tokens] == [t.text for t in tokens]
    assert tokens[-3].text == "Siyabonga" and tokens[-3].start == TEXT.index("Siyabonga")
    assert tokens[0].pos == "N01a"


def test_parser_handles_single_dict_shapes():
    tokens = parser.parse_tokens("Sawubona", SINGLE_TOKEN_PAYLOAD, tag_key="pos")
    assert [(t.text, t.start, t.end, t.pos) for t in tokens] == [("Sawubona", 0, 8, "V")]


def test_parser_skips_blank_paragraphs():
    payload = [{"doc": {"p": [{"lid": "NONE", "tokenised": True}] + POS_PAYLOAD[0]["doc"]["p"]}}]
    assert len(parser.parse_tokens(TEXT, payload)) == 10


def test_parser_builds_sentences():
    sentences = parser.parse_sentences(TEXT, POS_PAYLOAD)
    assert [s.text for s in sentences] == [
        "UNelson Mandela wazalelwa eMvezo.",
        "Wayengumongameli.",
        "Siyabonga kakhulu.",
    ]


def test_parser_groups_bio_tags_into_entities():
    entities = parser.parse_entities(TEXT, POS_PAYLOAD)
    assert [(e.text, e.label) for e in entities] == [("UNelson Mandela", "PERS"), ("eMvezo", "LOC")]


def test_parser_maps_language_labels_to_codes():
    guesses = parser.parse_language_guesses(
        ["a", "b", "c"], [["Tshivenḓa"], ["Sesotho sa Leboa"], ["Unsure"]]
    )
    assert [(g.code, g.name) for g in guesses] == [
        ("ve", "Tshivenda"),
        ("nso", "Sesotho sa Leboa"),
        (None, "Unsure"),
    ]


def test_parser_rejects_mismatched_language_labels():
    with pytest.raises(EngineError):
        parser.parse_language_guesses(["one line"], [["isiZulu"], ["Setswana"]])


# Model cache ----------------------------------------------------------------


class StubStore:
    def __init__(self, installed=(), download_works=True):
        self.installed = set(installed)
        self.download_works = download_works
        self.downloads = []
        self.lookups = 0

    def installed_languages(self, tech):
        self.lookups += 1
        return {lang for (t, lang) in self.installed if t == tech}

    def download(self, tech, language):
        self.downloads.append((tech, language))
        if self.download_works:
            self.installed.add((tech, language))


def test_model_cache_downloads_missing_models_once():
    store = StubStore()
    cache = ModelCache(store)
    cache.ensure("pos", "zu")
    cache.ensure("pos", "zu")
    assert store.downloads == [("pos", "zu")]
    assert cache.ready() == ["pos:zu"]


def test_model_cache_does_not_download_installed_models():
    store = StubStore(installed={("tok", "xh")})
    ModelCache(store).ensure("tok", "xh")
    assert store.downloads == []


def test_model_cache_only_checks_the_store_until_ready():
    store = StubStore(installed={("tok", "xh")})
    cache = ModelCache(store)
    cache.ensure("tok", "xh")
    cache.ensure("tok", "xh")
    assert store.lookups == 1


def test_model_cache_reports_failed_downloads():
    with pytest.raises(EngineError, match="could not be downloaded"):
        ModelCache(StubStore(download_works=False)).ensure("ner", "tn")


# Engine ---------------------------------------------------------------------


def test_engine_downloads_the_model_before_processing():
    core = StubCore()
    tokens = make_engine(core).tag(TEXT, "zu")
    assert core.downloads == [("pos", "zu")]
    assert core.processed == [("pos", "zu", "json")]
    assert tokens[1].pos == "NPP"


def test_engine_starts_ctextcore_lazily():
    created = []
    engine = CtextcoreEngine(
        core_factory=lambda: created.append(1) or StubCore(),
        java_check=lambda: JavaInfo("java", 21),
    )
    assert engine.health()["server_started"] is False and created == []
    engine.tokenise(TEXT, "zu")
    assert engine.health()["server_started"] is True and created == [1]


def test_engine_identifies_only_non_empty_lines():
    core = StubCore(payload=[["isiZulu"], ["Setswana"]], installed={"lid": ["zu"]})
    guesses = make_engine(core).identify("Ngiyabonga.\n\n  \nKe a leboga.")
    assert [(g.text, g.code) for g in guesses] == [("Ngiyabonga.", "zu"), ("Ke a leboga.", "tn")]


def test_engine_wraps_ctextcore_failures():
    core = StubCore(error=RuntimeError("Could not initialise NER for isiZulu"), installed={"ner": ["zu"]})
    with pytest.raises(EngineError, match="Could not initialise NER"):
        make_engine(core).recognise_entities(TEXT, "zu")


def test_engine_fails_at_construction_when_java_is_missing():
    def no_java():
        raise JavaNotAvailableError("Java was not found.")

    with pytest.raises(JavaNotAvailableError):
        CtextcoreEngine(core_factory=StubCore, java_check=no_java)


# Java check -----------------------------------------------------------------


@pytest.mark.parametrize(
    "output, expected",
    [
        ('openjdk version "17.0.21" 2026-10-24', 17),
        ('openjdk version "21" 2023-09-19', 21),
        ('java version "1.8.0_391"', 8),
        ("garbage", None),
    ],
)
def test_java_version_parsing(output, expected):
    assert parse_java_major_version(output) == expected


def test_check_java_rejects_a_java_stub_without_a_runtime(monkeypatch, tmp_path):
    import subprocess

    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "Unable to locate a Java Runtime."),
    )
    with pytest.raises(JavaNotAvailableError, match="did not report a Java version.*OpenJDK 17"):
        check_java(java_home=str(tmp_path))


def test_check_java_rejects_old_java(monkeypatch, tmp_path):
    import subprocess

    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/java")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, "", 'openjdk version "11.0.2"'),
    )
    with pytest.raises(JavaNotAvailableError, match="Java 11 found"):
        check_java(java_home=str(tmp_path))


def test_check_java_explains_how_to_fix_a_missing_java(monkeypatch, tmp_path):
    monkeypatch.setattr("shutil.which", lambda name: None)
    with pytest.raises(JavaNotAvailableError, match="Java was not found.*MZANSI_ENGINE=fake"):
        check_java(java_home=str(tmp_path))
