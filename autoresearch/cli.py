from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from .orchestrator import AutoResearchOrchestrator


SAMPLE_QUESTIONS = [
    "What are the primary mechanisms by which large language models hallucinate, and what mitigation strategies have been proposed?",
    "Summarise the history and current state of quantum error correction.",
    "How does the CRISPR-Cas9 gene editing mechanism work, and what are its main medical applications?",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AutoResearch multi-agent pipeline")
    parser.add_argument("--question", type=str, help="Research question to answer")
    parser.add_argument("--output-dir", type=str, default="outputs", help="Directory for markdown reports and traces")
    parser.add_argument("--api-key", type=str, default=os.getenv("OPENAI_API_KEY"), help="OpenAI API key")
    parser.add_argument("--base-url", type=str, default=os.getenv("OPENAI_BASE_URL"), help="OpenAI base URL")
    parser.add_argument("--default-model", type=str, default=os.getenv("OPENAI_MODEL", "llama4-scout-17b"), help="Model for planner/summarizer/critic")
    parser.add_argument(
        "--writer-model",
        type=str,
        default=os.getenv("OPENAI_WRITER_MODEL", os.getenv("OPENAI_MODEL", "llama4-scout-17b")),
        help="Model for writer, e.g. gpt-4o or llama4-scout-17b",
    )
    parser.add_argument("--max-critic-iters", type=int, default=2, help="Maximum critic loop iterations")
    parser.add_argument("--demo-samples", action="store_true", help="Run the three sample questions from the assignment")
    return parser


def main() -> None:
    load_dotenv()
    parser = build_parser()
    args = parser.parse_args()

    orchestrator = AutoResearchOrchestrator(
        output_dir=Path(args.output_dir),
        api_key=args.api_key,
        base_url=args.base_url,
        default_model=args.default_model,
        writer_model=args.writer_model,
    )

    questions = SAMPLE_QUESTIONS if args.demo_samples else [args.question]
    if not questions or questions == [None]:
        parser.error("Provide --question or use --demo-samples")

    for idx, question in enumerate(questions, start=1):
        if not question:
            continue
        result = orchestrator.run(question, max_critic_iters=args.max_critic_iters)
        print(f"[{idx}] Saved report to {result['report_path']}")
        print(f"[{idx}] Saved trace to {result['trace_path']}")
        print(f"[{idx}] Facts collected: {result['facts_count']}")


if __name__ == "__main__":
    main()
