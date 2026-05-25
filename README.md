# AutoResearch

AutoResearch is a lightweight multi-agent research pipeline that turns a plain-English question into an evidence-grounded Markdown report. It decomposes the question into focused sub-questions, retrieves free web evidence, extracts cited facts, critiques evidence coverage, optionally performs follow-up retrieval, and writes a final report with inline source links.

The system is intentionally small and inspectable: agents communicate through typed JSON-like schemas, every handoff is traceable, and generated reports are saved alongside run traces.

## Table of contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Agent responsibilities](#agent-responsibilities)
- [Execution flow](#execution-flow)
- [Repository structure](#repository-structure)
- [Data contracts](#data-contracts)
- [Setup](#setup)
- [Usage](#usage)
- [Configuration](#configuration)
- [Outputs](#outputs)
- [Design notes](#design-notes)
- [Limitations](#limitations)

## What it does

AutoResearch runs a complete research workflow from one command:

1. **Plan** the user question into 3 to 6 focused sub-questions.
2. **Retrieve** evidence snippets from Wikipedia and DuckDuckGo Instant Answer.
3. **Summarize** snippets into source-backed factual claims.
4. **Critique** the collected facts for gaps, contradictions, and missing coverage.
5. **Re-query** when the critic requests more evidence, capped by `--max-critic-iters`.
6. **Write** a polished Markdown report using only the collected facts.
7. **Trace** every major agent input and output to a JSON file.

## Architecture

```mermaid
flowchart TD
    User[User research question] --> CLI[CLI: autoresearch.cli]
    CLI --> Orchestrator[AutoResearchOrchestrator]

    Orchestrator --> Planner[PlannerAgent]
    Planner --> Plan[PlannerOutput<br/>sub_questions<br/>keywords<br/>scope]

    Plan --> RetrievalLoop{For each sub-question}
    RetrievalLoop --> Retriever[WebRetriever]
    Retriever --> Sources[(Wikipedia API<br/>DuckDuckGo Instant Answer)]
    Sources --> Snippets[RetrieverOutput<br/>snippets]

    Snippets --> Summarizer[SummarizerAgent]
    Summarizer --> Facts[SummarizerOutput<br/>facts]

    Facts --> Critic[CriticAgent]
    Critic --> Critique[CriticOutput<br/>gaps<br/>requery_needed<br/>requery_questions]
    Critique -->|follow-up needed| Followup[Follow-up retrieval + summarization]
    Followup --> Facts
    Critique -->|coverage acceptable or max iterations reached| Writer[WriterAgent]

    Writer --> Report[Markdown report]
    Orchestrator --> Trace[run_trace JSON]
    Report --> Outputs[(outputs/)]
    Trace --> Outputs
```

## Agent responsibilities

| Component | File | Responsibility | Input | Output |
|---|---|---|---|---|
| CLI | `autoresearch/cli.py` | Parses command-line arguments, loads environment variables, and runs one or more questions. | User flags such as `--question`, `--demo-samples`, `--default-model` | Console summary with report path, trace path, and fact count |
| Orchestrator | `autoresearch/orchestrator.py` | Coordinates the full pipeline, stores traces, manages critic loop, and writes output files. | Research question | Report path, trace path, fact count, scope, sub-questions |
| PlannerAgent | `autoresearch/agents.py` | Breaks a question into sub-questions and keywords. | Question string | `PlannerOutput` |
| WebRetriever | `autoresearch/retrieval.py` | Retrieves free web snippets from Wikipedia and DuckDuckGo. | Sub-question and keywords | `RetrieverOutput` |
| SummarizerAgent | `autoresearch/agents.py` | Converts snippets into concise factual claims with citations and confidence scores. | Sub-question and snippets | `SummarizerOutput` |
| CriticAgent | `autoresearch/agents.py` | Reviews evidence quality and decides whether follow-up retrieval is needed. | Facts and sub-questions | `CriticOutput` |
| WriterAgent | `autoresearch/agents.py` | Produces the final Markdown report from the fact table only. | Scope, sub-questions, facts | Markdown report text |
| LLMClient | `autoresearch/llm.py` | Wraps OpenAI-compatible chat calls and JSON parsing. | Prompt messages and model name | Text or parsed JSON |
| Schemas | `autoresearch/schemas.py` | Defines dataclasses used for structured handoffs. | Python objects | Serializable dictionaries |
| Utilities | `autoresearch/utils.py` | Provides JSON parsing, schema validation, slug generation, deduplication, and filesystem helpers. | Generic values | Validated or transformed values |

## Execution flow

```mermaid
sequenceDiagram
    actor U as User
    participant C as CLI
    participant O as Orchestrator
    participant P as Planner
    participant R as Retriever
    participant S as Summarizer
    participant K as Critic
    participant W as Writer
    participant F as outputs/

    U->>C: python -m autoresearch.cli --question "..."
    C->>O: run(question)
    O->>P: create research plan
    P-->>O: sub_questions, keywords, scope

    loop each sub-question
        O->>R: retrieve(sub_question, keywords)
        R-->>O: evidence snippets
        O->>S: summarize(sub_question, snippets)
        S-->>O: facts with source_url + confidence
    end

    loop up to max critic iterations
        O->>K: critique(all_facts, sub_questions)
        K-->>O: gaps + requery decision
        alt requery_needed
            O->>R: retrieve follow-up questions
            R-->>O: additional snippets
            O->>S: summarize follow-up evidence
            S-->>O: additional facts
        else enough coverage
            O->>O: stop critic loop
        end
    end

    O->>W: write(scope, sub_questions, all_facts)
    W-->>O: Markdown report
    O->>F: save report and run_trace JSON
    O-->>C: paths + fact count
```

## Critic loop

The critic loop is the quality-control layer. After the first retrieval and summarization pass, the critic inspects all facts and original sub-questions. If it finds missing coverage or weak evidence, it returns focused follow-up questions. The orchestrator then runs retrieval and summarization again for those follow-ups.

```mermaid
flowchart LR
    Facts[Collected facts] --> Critic[CriticAgent]
    Critic --> Decision{requery_needed?}
    Decision -->|No| Writer[WriterAgent]
    Decision -->|Yes| Followups[Follow-up questions]
    Followups --> Retriever[WebRetriever]
    Retriever --> Summarizer[SummarizerAgent]
    Summarizer --> MoreFacts[Additional facts]
    MoreFacts --> Critic
```

By default, the loop is capped at **2 iterations** through `--max-critic-iters 2`, so the pipeline stays bounded instead of researching forever.

## Repository structure

| Path | Purpose |
|---|---|
| `README.md` | Project overview, setup, architecture, and usage notes. |
| `requirements.txt` | Python dependencies: OpenAI SDK, Requests, and python-dotenv. |
| `autoresearch/__init__.py` | Package entry point exposing `AutoResearchOrchestrator`. |
| `autoresearch/cli.py` | Command-line interface and sample question runner. |
| `autoresearch/orchestrator.py` | Main pipeline coordinator and output writer. |
| `autoresearch/agents.py` | Planner, summarizer, critic, and writer agent classes. |
| `autoresearch/retrieval.py` | Wikipedia and DuckDuckGo retrieval implementation. |
| `autoresearch/llm.py` | OpenAI-compatible LLM wrapper and JSON response helper. |
| `autoresearch/prompts.py` | System prompts and output schema instructions for LLM agents. |
| `autoresearch/schemas.py` | Dataclasses for planner, retriever, summarizer, critic, writer, and trace events. |
| `autoresearch/utils.py` | Validation, parsing, deduplication, slugging, and filesystem utilities. |
| `outputs/` | Runtime output directory for generated reports and traces. Created automatically if missing. |

## Data contracts

Agents pass structured data rather than loose text blobs. The main contracts are:

| Schema | Fields | Produced by | Consumed by |
|---|---|---|---|
| `PlannerOutput` | `sub_questions`, `keywords`, `scope` | `PlannerAgent` | Orchestrator, retriever loop, writer |
| `RetrieverInput` | `sub_question`, `keywords` | Orchestrator | `WebRetriever`, trace logs |
| `Snippet` | `text`, `url`, `title` | `WebRetriever` | `SummarizerAgent` |
| `RetrieverOutput` | `snippets` | Orchestrator wrapper around retrieved snippets | Trace logs, summarizer input |
| `Fact` | `claim`, `source_url`, `confidence` | `SummarizerAgent` | `CriticAgent`, `WriterAgent` |
| `SummarizerOutput` | `facts` | `SummarizerAgent` | Orchestrator, trace logs |
| `CriticOutput` | `gaps`, `requery_needed`, `requery_questions` | `CriticAgent` | Orchestrator critic loop |
| `WriterInput` | `sub_questions`, `all_facts`, `scope` | Orchestrator | `WriterAgent`, trace logs |
| `TraceEvent` | `agent`, `stage`, `payload` | Orchestrator | `run_trace_*.json` |

## Setup

### 1. Create and activate a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Create a `.env` file in the repository root:

```bash
cat > .env <<'EOF'
OPENAI_API_KEY=your_api_key_here
# Optional: use an OpenAI-compatible provider or gateway
# OPENAI_BASE_URL=https://your-provider.example.com/v1
# Optional: override the default model used by planner/summarizer/critic
# OPENAI_MODEL=llama4-scout-17b
# Optional: use a separate model for report writing
# OPENAI_WRITER_MODEL=gpt-4o
EOF
```

The CLI also accepts these values as flags, so environment variables are convenient but not the only option.

## Usage

### Run one research question

```bash
python -m autoresearch.cli --question "Explain the architecture and key innovations of the Transformer model."
```

### Run the bundled sample questions

```bash
python -m autoresearch.cli --demo-samples
```

The sample runner executes three built-in questions covering LLM hallucination, quantum error correction, and CRISPR-Cas9.

### Choose models

```bash
python -m autoresearch.cli \
  --question "What are the tradeoffs of retrieval-augmented generation?" \
  --default-model llama4-scout-17b \
  --writer-model gpt-4o
```

### Change output directory

```bash
python -m autoresearch.cli \
  --question "How do transformer attention mechanisms work?" \
  --output-dir research_outputs
```

### Adjust critic loop limit

```bash
python -m autoresearch.cli \
  --question "What are the main risks and benefits of CRISPR therapies?" \
  --max-critic-iters 3
```

## Configuration

| Setting | Source | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | `.env`, environment, or `--api-key` | None | API key for the OpenAI-compatible chat client. |
| `OPENAI_BASE_URL` | `.env`, environment, or `--base-url` | Provider default | Optional base URL for OpenAI-compatible providers. |
| `OPENAI_MODEL` | `.env`, environment, or `--default-model` | `llama4-scout-17b` | Model used by planner, summarizer, and critic. |
| `OPENAI_WRITER_MODEL` | `.env`, environment, or `--writer-model` | Falls back to `OPENAI_MODEL` or `llama4-scout-17b` | Model used by the writer agent. |
| `--output-dir` | CLI flag | `outputs` | Directory for Markdown reports and trace files. |
| `--max-critic-iters` | CLI flag | `2` | Maximum number of critic-guided follow-up retrieval rounds. |

## Outputs

Each run writes two files to the configured output directory:

| Output | Filename pattern | Description |
|---|---|---|
| Report | `<slugified-question>.md` | Final Markdown research report with sections, citations, and limitations. |
| Trace | `run_trace_<slugified-question>_<timestamp>.json` | JSON trace containing major agent inputs and outputs. |

A successful CLI run prints:

```text
[1] Saved report to outputs/<slug>.md
[1] Saved trace to outputs/run_trace_<slug>_<timestamp>.json
[1] Facts collected: <count>
```

## Design notes

- Agents are isolated and communicate through serializable schema objects.
- LLM agents are instructed to return strict JSON when structured output is required.
- `safe_parse()` strips code fences and retries once if JSON parsing fails.
- Schema validation checks required keys, string lists, nested keyword lists, fact structure, and confidence ranges.
- Retrieval uses free public endpoints only: Wikipedia search/extract APIs and DuckDuckGo Instant Answer.
- The writer receives the scope, sub-questions, and extracted facts, not raw web snippets.
- The writer prompt explicitly forbids adding outside knowledge beyond the provided fact table.
- Trace files make runs auditable without needing to rerun the pipeline.

## Limitations

| Limitation | Impact |
|---|---|
| Retrieval depends on Wikipedia and DuckDuckGo Instant Answer. | Coverage can be shallow, uneven, or missing for niche and very recent topics. |
| The retriever is not a full web crawler. | It does not deeply browse arbitrary websites or follow citation chains. |
| LLM outputs still require validation. | Malformed JSON gets one retry, but persistent schema failures can stop the run. |
| The writer only uses extracted facts. | Reports may omit useful context when retrieval or summarization misses it. |
| Confidence scores come from the summarizer. | They are useful for ranking evidence strength, but they are not formal statistical probabilities. |
| No persistent cache is implemented. | Repeated runs may call the same retrieval and LLM endpoints again. |

## Development checklist

Before committing changes, run at least one smoke test:

```bash
python -m autoresearch.cli --question "What is retrieval-augmented generation?"
```

Then inspect:

```bash
ls outputs
cat outputs/run_trace_*.json | head
```

The success condition: a report file exists, a trace file exists, and the trace shows the expected planner, retriever, summarizer, critic, and writer stages.
