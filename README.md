# AutoResearch

A multi-agent research pipeline that takes a plain-English question, plans sub-questions, retrieves free web evidence, summarizes facts, critiques coverage, and writes a Markdown report.

## What is included
- **5 agent classes**: Planner, Retriever, Summarizer, Critic, Writer
- **Structured JSON message passing** between agents
- **Schema validation** before each handoff
- **safe_parse()** with one retry on malformed JSON
- **Critic loop capped at 2 iterations**
- **Wikipedia + DuckDuckGo Instant Answer retrieval**
- **Markdown report generation** with citations
- **run_trace_*.json** logs for every agent input/output
- **Optional writer model flag** for `gpt-4o`

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# fill in OPENAI_API_KEY in .env
```

## Run one question
```bash
python -m autoresearch.cli --question "Explain the architecture and key innovations of the Transformer model."
```

## Run the three sample reports
```bash
python -m autoresearch.cli --demo-samples
```

## File outputs
Reports are written to `outputs/` as Markdown. Trace files are saved alongside them as `run_trace_<slug>_<timestamp>.json`.

## Design notes
- All agents are isolated and communicate via serializable JSON payloads.
- The retriever never uses paid APIs.
- The writer only sees the fact table, not the original web snippets.
- Confidence values are numeric floats in the `[0, 1]` range.

## Known limitations
- DuckDuckGo and Wikipedia results can be incomplete or uneven.
- The writer can only cite the URLs it is given, not external context.
- Web retrieval quality depends on the question wording.
- This code assumes the OpenAI API key is available in `OPENAI_API_KEY`.
