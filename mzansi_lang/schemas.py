"""Pydantic models for the HTTP API (requests, responses and errors)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .domain import LanguageGuess
from .languages import Language
from .service import AUTO_DETECT, AnalysisResult, Identification, LanguageSupport, TaskSupport

MAX_TEXT_LENGTH = 5000


class LanguageOut(BaseModel):
    code: str = Field(examples=["zu"])
    name: str = Field(examples=["isiZulu"])

    @classmethod
    def from_domain(cls, language: Language) -> "LanguageOut":
        return cls(code=language.code, name=language.name)


class LanguageInfo(LanguageOut):
    tasks: list[str] = Field(description="Tasks available for this language.")

    @classmethod
    def from_support(cls, support: LanguageSupport) -> "LanguageInfo":
        return cls(code=support.language.code, name=support.language.name, tasks=support.tasks)


class TaskInfo(BaseModel):
    name: str
    label: str
    languages: list[str]

    @classmethod
    def from_support(cls, support: TaskSupport) -> "TaskInfo":
        return cls(name=support.name, label=support.label, languages=support.languages)


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH, examples=["Ngiyabonga kakhulu."])

    @field_validator("text")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must contain more than whitespace")
        return value


class IdentifyRequest(TextRequest):
    pass


class LineLanguage(BaseModel):
    text: str
    code: str | None = Field(description="Language code, or null when the identifier is unsure.")
    name: str

    @classmethod
    def from_domain(cls, guess: LanguageGuess) -> "LineLanguage":
        return cls(text=guess.text, code=guess.code, name=guess.name)


class IdentifyResponse(BaseModel):
    language: LanguageOut | None = Field(
        description="The language of most of the text, or null if it could not be identified."
    )
    lines: list[LineLanguage]

    @classmethod
    def from_domain(cls, result: Identification) -> "IdentifyResponse":
        return cls(
            language=LanguageOut.from_domain(result.language) if result.language else None,
            lines=[LineLanguage.from_domain(g) for g in result.lines],
        )


class AnalyseRequest(TextRequest):
    language: str = Field(
        default=AUTO_DETECT,
        description=f"A language code from GET /languages, or '{AUTO_DETECT}'.",
        examples=["zu"],
    )
    tasks: list[str] = Field(
        min_length=1,
        description="Task names from GET /tasks.",
        examples=[["tokenise", "pos", "entities"]],
    )


class AnalyseResponse(BaseModel):
    language: LanguageOut
    detected: bool = Field(description="True when the language was auto detected.")
    results: dict[str, list[dict[str, Any]]] = Field(
        description="One entry per task. Offsets are character positions in the input text.",
        examples=[
            {
                "tokenise": [{"text": "Sawubona", "start": 0, "end": 8, "pos": None}],
                "pos": [{"text": "Sawubona", "start": 0, "end": 8, "pos": "V"}],
                "entities": [{"text": "Thabo", "label": "PERS", "start": 9, "end": 14}],
            }
        ],
    )

    @classmethod
    def from_domain(cls, result: AnalysisResult) -> "AnalyseResponse":
        return cls(
            language=LanguageOut.from_domain(result.language),
            detected=result.detected,
            results={
                name: [asdict(item) for item in items] for name, items in result.results.items()
            },
        )


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    engine: dict[str, Any]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
