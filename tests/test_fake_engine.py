import pytest

from engine_contract import EngineContract
from mzansi_lang.engines import FakeEngine


class TestFakeEngineContract(EngineContract):
    @pytest.fixture
    def engine(self):
        return FakeEngine()


def test_fake_identifier_uses_its_lexicon():
    guesses = FakeEngine().identify("Ngiyabonga kakhulu\nDankie baie vir die kos\nxyz")
    assert [g.code for g in guesses] == ["zu", "af", None]
    assert guesses[2].name == "Unsure"


def test_fake_entities_group_capitalised_runs():
    entities = FakeEngine().recognise_entities("Sihlala e Nelson Mandela Bay.", "zu")
    assert [(e.text, e.label) for e in entities] == [("Nelson Mandela Bay", "MISC")]
