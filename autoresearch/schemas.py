from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List


@dataclass(frozen=True)
class PlannerOutput:
    sub_questions: List[str]
    keywords: List[List[str]]
    scope: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetrieverInput:
    sub_question: str
    keywords: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Snippet:
    text: str
    url: str
    title: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RetrieverOutput:
    snippets: List[Snippet]

    def to_dict(self) -> Dict[str, Any]:
        return {"snippets": [snippet.to_dict() for snippet in self.snippets]}


@dataclass(frozen=True)
class SummarizerInput:
    sub_question: str
    snippets: List[Snippet]

    def to_dict(self) -> Dict[str, Any]:
        return {"sub_question": self.sub_question, "snippets": [s.to_dict() for s in self.snippets]}


@dataclass(frozen=True)
class Fact:
    claim: str
    source_url: str
    confidence: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SummarizerOutput:
    facts: List[Fact]

    def to_dict(self) -> Dict[str, Any]:
        return {"facts": [fact.to_dict() for fact in self.facts]}


@dataclass(frozen=True)
class CriticInput:
    all_facts: List[Fact]
    sub_questions: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "all_facts": [fact.to_dict() for fact in self.all_facts],
            "sub_questions": list(self.sub_questions),
        }


@dataclass(frozen=True)
class CriticOutput:
    gaps: List[str]
    requery_needed: bool
    requery_questions: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class WriterInput:
    sub_questions: List[str]
    all_facts: List[Fact]
    scope: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sub_questions": list(self.sub_questions),
            "all_facts": [fact.to_dict() for fact in self.all_facts],
            "scope": self.scope,
        }


@dataclass(frozen=True)
class TraceEvent:
    agent: str
    stage: str
    payload: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
