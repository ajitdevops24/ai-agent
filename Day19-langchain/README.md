# Day 19: LangChain DevOps Agent

## Goal

Build a LangChain DevOps assistant that combines live Linux checks with a local runbook search. The project demonstrates both a plain LCEL RAG chain and a LangChain agent that calls MCP tools.

## What I built

| File | Responsibility |
|------|----------------|
| `core.py` | Configures the Ollama chat and embedding models, builds the in-memory runbook retriever, and defines `search_runbook` |
| `chain.py` | Runs a plain RAG chain that retrieves runbook context, calls the model once, and prints the answer |
| `agent.py` | Starts a FastMCP server, discovers its tools, creates a LangChain agent, and runs an interactive prompt |
| `server.py` | Exposes `memory_usage`, `disk_usage` and `check_port` as MCP tools |
| `knowledge/` | Docker, Kubernetes and Linux runbook text used for retrieval |
| `screenshots/` | Example terminal output for the chain and agent |

## Tech used

Python 3.12, LangChain, LangChain MCP Adapters, LangChain Ollama, LangChain text splitters, FastMCP, Ollama, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run

From the repository root, activate the project environment and install the repository requirements:

```bash
source .venv312/bin/activate
python -m pip install -r requirements.txt
```

Copy the example environment file and make sure the model values are available:

```bash
cp .env.example Day19-langchain/.env
ollama pull qwen3:1.7b
ollama pull nomic-embed-text
```

Start Ollama, then run either entry point:

```bash
python Day19-langchain/chain.py
```

or:

```bash
python Day19-langchain/agent.py
```

The chain prompt supports `search <query>` to show retrieved chunks without calling the chat model. The agent prompt accepts `quit` to exit. The agent starts `server.py` automatically, so do not start the MCP server separately.

## How it works

```mermaid
flowchart TD
    Q["DevOps question"] --> C{"Chain or agent?"}
    C -->|"chain.py"| R["Retrieve runbook chunks"]
    R --> P["Prompt + context"]
    P --> M["Ollama chat model"]
    M --> A["Final answer"]
    C -->|"agent.py"| AG["LangChain agent"]
    AG -->|"memory_usage / disk_usage / check_port"| MCP["FastMCP server"]
    AG -->|"search_runbook"| KB["In-memory runbook store"]
    MCP --> AG
    KB --> AG
    AG --> A
```

1. `core.py` reads `MODEL`, `BASE_URL` and optional `EMBED_MODEL` values from `Day19-langchain/.env`.
2. Runbook text is split into chunks and embedded with Ollama into an in-memory vector store.
3. `chain.py` uses an LCEL retriever -> prompt -> model -> parser pipeline for a single model call.
4. `agent.py` starts `server.py` over MCP, discovers the three live-system tools, and adds `search_runbook`.
5. The agent decides which tools to call and answers from the tool results.

## Output

![LangChain chain demo](./screenshots/chain-demo.png)

![LangChain agent demo](./screenshots/agent-demo.png)

The screenshots show the interactive chain and agent. The agent prints its discovered tool names, each tool call and the final answer.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| LCEL | LangChain Expression Language for composing retrievers, prompts, models and parsers |
| RAG | Retrieval-Augmented Generation: add relevant runbook context to a model prompt |
| MCP | Model Context Protocol for exposing tools from a separate server process |
| Tool | A callable function the model can request by name |
| In-memory vector store | Local runbook embeddings held only for the current process |

## Limitations

- The MCP tools read Linux `/proc/meminfo`, use Linux disk statistics, and are intended for Linux hosts.
- The in-memory vector store and retrieved chunks disappear when the process exits.
- `search_runbook` accepts only `docker`, `kubernetes` or `linux` topics.
- The agent uses a local model, so tool selection and answer quality depend on the selected Ollama model.
- The chain answers only from retrieved runbook context and may say it does not know when context is insufficient.
- `server.py` is started by `agent.py`; direct MCP server use is not required for this project.
