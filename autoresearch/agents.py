from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .llm import LLMClient
from .prompts import (
    CRITIC_SYSTEM_PROMPT,
    PLANNER_SYSTEM_PROMPT,
    SUMMARIZER_SYSTEM_PROMPT,
    WRITER_SYSTEM_PROMPT,
)
from .schemas import CriticOutput, Fact, PlannerOutput, Snippet, SummarizerOutput
from .utils import (
    validate_facts,
    validate_keys,
    validate_nested_string_list,
    validate_string_list,
)


@dataclass
class PlannerAgent:
    llm: LLMClient
    model: str = "llama4-scout-17b"

    def run(self, question: str) -> PlannerOutput:
        raw = self.llm.chat_json(
            system=PLANNER_SYSTEM_PROMPT,
            user=f"Research question:\n{question}",
            model=self.model,
            temperature=0.2,
        )
        validate_keys(raw, ["sub_questions", "keywords", "scope"], "Planner output")
        sub_questions = validate_string_list(raw["sub_questions"], "Planner.sub_questions")
        keywords = validate_nested_string_list(raw["keywords"], "Planner.keywords")
        scope = raw["scope"]
        if not isinstance(scope, str):
            raise ValueError("Planner.scope must be a string")
        if len(sub_questions) != len(keywords):
            raise ValueError("Planner must return matching lengths for sub_questions and keywords")
        return PlannerOutput(sub_questions=sub_questions, keywords=keywords, scope=scope)


@dataclass
class SummarizerAgent:
    llm: LLMClient
    model: str = "llama4-scout-17b"

    def run(self, sub_question: str, snippets: List[Snippet]) -> SummarizerOutput:
        if not snippets:
            return SummarizerOutput(facts=[])

        payload = {
            "sub_question": sub_question,
            "snippets": [snippet.to_dict() for snippet in snippets],
        }
        raw = self.llm.chat_json(
            system=SUMMARIZER_SYSTEM_PROMPT,
            user=f"Summarize the following evidence as JSON only:\n{payload}",
            model=self.model,
            temperature=0.2,
        )
        validate_keys(raw, ["facts"], "Summarizer output")
        facts_raw = validate_facts(raw["facts"])
        facts = [Fact(**item) for item in facts_raw]
        return SummarizerOutput(facts=facts)


@dataclass
class CriticAgent:
    llm: LLMClient
    model: str = "llama4-scout-17b"

    def run(self, all_facts: List[Fact], sub_questions: List[str]) -> CriticOutput:
        payload = {
            "all_facts": [fact.to_dict() for fact in all_facts],
            "sub_questions": list(sub_questions),
        }
        raw = self.llm.chat_json(
            system=CRITIC_SYSTEM_PROMPT,
            user=f"Critique the evidence set as JSON only:\n{payload}",
            model=self.model,
            temperature=0.1,
        )
        validate_keys(raw, ["gaps", "requery_needed", "requery_questions"], "Critic output")
        gaps = validate_string_list(raw["gaps"], "Critic.gaps")
        requery_questions = validate_string_list(raw["requery_questions"], "Critic.requery_questions")
        requery_needed = bool(raw["requery_needed"])
        return CriticOutput(gaps=gaps, requery_needed=requery_needed, requery_questions=requery_questions)


@dataclass
class WriterAgent:
    llm: LLMClient
    model: str = "llama4-scout-17b"

    def run(self, sub_questions: List[str], all_facts: List[Fact], scope: str) -> str:
        if not all_facts:
            return (
                "# Research Report\n\n"
                "## Executive Summary\n"
                "No verified facts were collected, so no evidence-based report could be produced.\n\n"
                "## Limitations\n"
                "The retriever returned no usable snippets, so the report could not be grounded in evidence."
            )

        facts_block = "\n".join(
            f"- {fact.claim} (source: {fact.source_url}, confidence: {fact.confidence:.2f})"
            for fact in all_facts
        )
        payload = (
            f"Scope:\n{scope}\n\n"
            f"Sub-questions:\n{chr(10).join(f'- {q}' for q in sub_questions)}\n\n"
            f"Facts:\n{facts_block}"
        )
        return self.llm.chat_text(
            system=WRITER_SYSTEM_PROMPT,
            user=payload,
            model=self.model,
            temperature=0.2,
        )
