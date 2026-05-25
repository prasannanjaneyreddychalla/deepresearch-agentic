from autoresearch.cli import SAMPLE_QUESTIONS
from autoresearch.orchestrator import AutoResearchOrchestrator


def main() -> None:
    orchestrator = AutoResearchOrchestrator(output_dir="outputs")
    for question in SAMPLE_QUESTIONS:
        orchestrator.run(question)


if __name__ == "__main__":
    main()
