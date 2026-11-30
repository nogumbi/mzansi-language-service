"""Task abstraction and registry.

Open/closed: the service never names a concrete task. A new task is a new
class decorated with ``@registry.register``; no existing code changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Iterator

from ..domain import Capability, UnknownTaskError
from ..engines.base import LanguageEngine


class Task(ABC):
    """One unit of analysis exposed through ``POST /analyse``.

    Subclasses take the narrow engine protocol they need in ``__init__``
    (interface segregation) and return JSON friendly dataclasses from ``run``.
    """

    name: ClassVar[str]
    label: ClassVar[str]
    capability: ClassVar[Capability]

    @abstractmethod
    def run(self, text: str, language: str) -> list[Any]: ...


class TaskRegistry:
    def __init__(self) -> None:
        self._tasks: dict[str, type[Task]] = {}

    def register(self, task_cls: type[Task]) -> type[Task]:
        """Register a task class. Usable as a class decorator."""
        if task_cls.name in self._tasks:
            raise ValueError(f"A task named '{task_cls.name}' is already registered.")
        self._tasks[task_cls.name] = task_cls
        return task_cls

    def get(self, name: str) -> type[Task]:
        try:
            return self._tasks[name]
        except KeyError:
            known = ", ".join(sorted(self._tasks))
            raise UnknownTaskError(f"Unknown task '{name}'. Available tasks: {known}.") from None

    def create(self, name: str, engine: LanguageEngine) -> Task:
        # Every engine satisfies every capability protocol, so the task can
        # take the engine as whichever narrow protocol it declared.
        return self.get(name)(engine)  # type: ignore[call-arg]

    def names(self) -> list[str]:
        return list(self._tasks)

    def __iter__(self) -> Iterator[type[Task]]:
        return iter(self._tasks.values())

    def __contains__(self, name: object) -> bool:
        return name in self._tasks
