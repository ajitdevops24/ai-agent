# Day 18: Autonomous Research Agent

## Goal

Build a small autonomous research agent that searches the web, reads sources, stores findings, verifies evidence with a local LLM, and writes a report from verified findings only.

## What I built

| File | Responsibility |
|------|----------------|
| `main.py` | Research plan, agent tool loop, report generation and command-line entry point |
| `tools.py` | Web search, webpage reading, research-note storage and evidence verification |

The separate test and demo files from the raw project were consolidated into this two-file implementation. The agent runs directly from `main.py`, so it reaches the first model call sooner.

## Tech used

Python, Ollama, `ollama` Python package, `requests`, BeautifulSoup, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run

From the repository root:

```bash
source .venv312/bin/activate
python -m pip install ollama requests beautifulsoup4 python-dotenv
cp .env.example Day18-research-agent/.env
ollama pull qwen3:1.7b
python Day18-research-agent/main.py "Research the role of AI agents in software development"
```

You can also omit the request and enter it at the prompt:

```bash
python Day18-research-agent/main.py
```

The agent needs internet access for web search and webpage reading. Make sure Ollama is running and the model in `.env` is available.

## How it works

```mermaid
flowchart TD
    R["Research request"] --> P["Create research plan"]
    P --> A["Agent loop"]
    A -->|"search_web"| W["Web search"]
    A -->|"read_webpage"| X["Webpage text"]
    A -->|"add_research_note"| N["In-memory notes"]
    A -->|"verify_finding"| V{"Evidence supports finding?"}
    V -- "yes" --> N
    V -- "no" --> A
    N -->|"verified findings"| G["Generate report"]
    G --> O["Final report"]
```

1. **Plan:** the model creates a short numbered research plan.
2. **Search:** the agent calls `search_web()` to find relevant sources.
3. **Read:** the agent calls `read_webpage()` to extract text from a source.
4. **Store:** the agent extracts a claim and calls `add_research_note()` with the source, finding and evidence.
5. **Verify:** `verify_finding()` asks the model whether the evidence supports the claim. Only supported notes are marked verified.
6. **Complete:** the agent stops only when at least one verified finding exists.
7. **Report:** `generate_report()` creates a structured report using verified findings only.

The agent uses a plain Python tool loop. It does not use LangGraph or CrewAI, so there is no framework startup or extra orchestration step before the first model call.

## Output

![Research agent demo](./screenshots/research-agent-demo.png)

The screenshot shows the research request, a seven-step plan and the first agent loop:

- The agent called `search_web()` several times with focused queries.
- It called `read_webpage()` for a source URL.
- It called `verify_finding()` for the extracted claims.
- The first loop did not produce a verified finding, so the agent continued to step 2.
- Step 2 attempted to finish without verified findings and asked the agent to continue researching.

The terminal also shows:

- the research plan
- each agent step
- tool names and arguments
- tool results
- the number of verified findings
- the final structured report

When at least one finding is verified, the report contains Executive Summary, Introduction, Key Findings, Analysis, Limitations, Conclusion and Sources.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Agent loop | A model call followed by optional tool calls, repeated until completion |
| Tool | A Python function the model can request by name |
| Research note | A source, claim and supporting evidence stored in memory |
| Verification | A model check that the evidence supports the claim |
| Verified finding | A note marked supported by the verification step |
| Grounded report | A report generated only from verified findings |

## Limitations

- Research notes are stored only in memory and disappear when the process exits.
- Web search depends on DuckDuckGo HTML, which can change or block requests.
- `read_webpage()` extracts text but does not handle JavaScript-rendered pages.
- The verifier is a model check, not a factual authority. The evidence and source should still be reviewed by a person.
- The agent can make several model and web calls, so a complete run may take time.
- The agent uses a single local model for planning, tool decisions, verification and report writing.
