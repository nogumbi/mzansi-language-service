import pytest

from mzansi_lang.domain import Capability, Token, UnknownTaskError
from mzansi_lang.engines import FakeEngine
from mzansi_lang.engines.base import Tokeniser
from mzansi_lang.tasks import Task, TaskRegistry, default_registry


def test_default_registry_has_the_builtin_tasks():
    assert default_registry.names() == ["tokenise", "sentences", "pos", "entities", "language_id"]


def test_unknown_task_raises_a_clear_error():
    with pytest.raises(UnknownTaskError, match="Unknown task 'stem'.*tokenise"):
        default_registry.get("stem")


def test_duplicate_registration_is_rejected():
    registry = TaskRegistry()

    class Once(Task):
        name, label, capability = "once", "Once", Capability.TOKENISE

        def run(self, text, language):
            return []

    registry.register(Once)
    with pytest.raises(ValueError, match="already registered"):
        registry.register(Once)


def test_new_task_can_be_added_without_changing_existing_code():
    """Open/closed: a brand new task only needs a class and a registration."""
    registry = TaskRegistry()

    @registry.register
    class WordCountTask(Task):
        name = "word_lengths"
        label = "Word lengths"
        capability = Capability.TOKENISE

        def __init__(self, tokeniser: Tokeniser) -> None:
            self._tokeniser = tokeniser

        def run(self, text: str, language: str) -> list[int]:
            return [len(t.text) for t in self._tokeniser.tokenise(text, language)]

    task = registry.create("word_lengths", FakeEngine())
    assert "word_lengths" in registry
    assert task.run("Molo mhlobo", "xh") == [4, 6]


def test_tasks_only_need_their_narrow_protocol():
    """Interface segregation: a tokeniser alone is enough for the tokenise task."""

    class OnlyTokeniser:
        def tokenise(self, text, language):
            return [Token(text, 0, len(text))]

    task_cls = default_registry.get("tokenise")
    assert task_cls(OnlyTokeniser()).run("Sawubona", "zu") == [Token("Sawubona", 0, 8)]
