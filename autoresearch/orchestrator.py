from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from .agents import CriticAgent, PlannerAgent, SummarizerAgent, WriterAgent
from .llm import LLMClient
from .retrieval import RetrievalConfig, WebRetriever
from .schemas import Fact, RetrieverInput, RetrieverOutput, TraceEvent, WriterInput
from .utils import dedupe_preserve_order, ensure_dir, slugify


STOPWORDS = {
    "what", "when", "where", "which", "that", "this", "with", "from", "into",
    "does", "do", "did", "how", "why", "are", "was", "were", "the", "and",
    "for", "of", "in", "on", "to", "by", "is", "it", "model", "models",
    "about", "into", "over", "under", "between", "within", "their", "there",
}


class AutoResearchOrchestrator:
    def __init__(
        self,
        *,
        output_dir: str | Path = "outputs",
        api_key: str | None = None,
        base_url: str | None = None,
        default_model: str = "llama4-scout-17b",
        writer_model: str = "llama4-scout-17b",
        retrieval_config: RetrievalConfig | None = None,
    ) -> None:
        self.output_dir = Path(output_dir)
        ensure_dir(self.output_dir)
        self.llm = LLMClient(api_key=api_key, base_url=base_url, default_model=default_model)
        self.retriever = WebRetriever(config=retrieval_config)
        self.planner = PlannerAgent(self.llm, model=default_model)
        self.summarizer = SummarizerAgent(self.llm, model=default_model)
        self.critic = CriticAgent(self.llm, model=default_model)
        self.writer = WriterAgent(self.llm, model=writer_model)

    def run(self, question: str, *, max_critic_iters: int = 2) -> dict:
        trace: List[TraceEvent] = []
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        slug = slugify(question)

        plan = self.planner.run(question)
        trace.append(TraceEvent(agent="planner", stage="output", payload=plan.to_dict()))

        all_facts: List[Fact] = []
        for sub_question, keywords in zip(plan.sub_questions, plan.keywords):
            retriever_input = RetrieverInput(sub_question=sub_question, keywords=keywords)
            trace.append(TraceEvent(agent="retriever", stage="input", payload=retriever_input.to_dict()))
            snippets = self.retriever.retrieve(sub_question, keywords)
            retriever_output = RetrieverOutput(snippets=snippets)
            trace.append(TraceEvent(agent="retriever", stage="output", payload=retriever_output.to_dict()))

            trace.append(
                TraceEvent(
                    agent="summarizer",
                    stage="input",
                    payload={"sub_question": sub_question, "snippets": [s.to_dict() for s in snippets]},
                )
            )
            summary = self.summarizer.run(sub_question, snippets)
            trace.append(TraceEvent(agent="summarizer", stage="output", payload=summary.to_dict()))
            all_facts.extend(summary.facts)

        critic_round = 0
        while critic_round < max_critic_iters:
            critic_round += 1
            critic_input = {"all_facts": [f.to_dict() for f in all_facts], "sub_questions": plan.sub_questions}
            trace.append(TraceEvent(agent="critic", stage=f"input_round_{critic_round}", payload=critic_input))
            critique = self.critic.run(all_facts, plan.sub_questions)
            trace.append(TraceEvent(agent="critic", stage=f"output_round_{critic_round}", payload=critique.to_dict()))

            if not critique.requery_needed or not critique.requery_questions:
                break

            new_facts: List[Fact] = []
            for followup in dedupe_preserve_order(critique.requery_questions):
                followup_keywords = self._keywords_from_question(followup)
                retriever_input = RetrieverInput(sub_question=followup, keywords=followup_keywords)
                trace.append(
                    TraceEvent(
                        agent="retriever",
                        stage=f"input_followup_round_{critic_round}",
                        payload=retriever_input.to_dict(),
                    )
                )
                snippets = self.retriever.retrieve(followup, followup_keywords)
                trace.append(
                    TraceEvent(
                        agent="retriever",
                        stage=f"output_followup_round_{critic_round}",
                        payload=RetrieverOutput(snippets=snippets).to_dict(),
                    )
                )
                trace.append(
                    TraceEvent(
                        agent="summarizer",
                        stage=f"input_followup_round_{critic_round}",
                        payload={"sub_question": followup, "snippets": [s.to_dict() for s in snippets]},
                    )
                )
                summary = self.summarizer.run(followup, snippets)
                trace.append(
                    TraceEvent(
                        agent="summarizer",
                        stage=f"output_followup_round_{critic_round}",
                        payload=summary.to_dict(),
                    )
                )
                new_facts.extend(summary.facts)

            all_facts.extend(new_facts)

        writer_input = WriterInput(sub_questions=plan.sub_questions, all_facts=all_facts, scope=plan.scope)
        trace.append(TraceEvent(agent="writer", stage="input", payload=writer_input.to_dict()))
        report = self.writer.run(plan.sub_questions, all_facts, plan.scope)
        trace.append(TraceEvent(agent="writer", stage="output", payload={"markdown": report}))

        report_path = self.output_dir / f"{slug}.md"
        report_path.write_text(report, encoding="utf-8")

        trace_path = self.output_dir / f"run_trace_{slug}_{run_id}.json"
        trace_path.write_text(
            json.dumps([event.to_dict() for event in trace], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return {
            "question": question,
            "scope": plan.scope,
            "report_path": str(report_path),
            "trace_path": str(trace_path),
            "facts_count": len(all_facts),
            "sub_questions": plan.sub_questions,
        }

    @staticmethod
    def _keywords_from_question(question: str) -> List[str]:
        words = [w.strip(" ,.;:!?()[]{}\"'\n\t").lower() for w in question.split()]
        filtered = [w for w in words if len(w) > 3 and w not in STOPWORDS]
        if not filtered:
            filtered = [w.strip(" ,.;:!?()[]{}\"'\n\t").lower() for w in question.split() if len(w.strip(" ,.;:!?()[]{}\"'\n\t")) > 3]
        return dedupe_preserve_order(filtered)[:8]
