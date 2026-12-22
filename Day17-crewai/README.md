# Day 17: CrewAI Sequential Multi-Agent Workflow

## Goal

Build a three-agent DevOps workflow with CrewAI. A system checker reads real RAM and disk values through MCP tools, a Python developer writes a monitoring script from those values, and a reviewer checks the generated script.

## What I built

| File | Responsibility |
|------|----------------|
| `main.py` | Runs the CrewAI crew or the standalone memory demo |
| `crew.py` | Defines the Ollama LLM, MCP-backed tools, three agents, three tasks and the sequential crew |
| `server.py` | FastMCP server that exposes RAM, disk and TCP-port tools |
| `.env` | Local Ollama model and API settings |
| `screenshots/crewai-demo.png` | Screenshot of the successful CrewAI run |

## Tech used

Python 3.12, CrewAI 1.15.54, FastMCP 3.4.17, MCP 1.30.0, Ollama with an OpenAI-compatible API, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run

The current CrewAI dependency chain needs Python 3.12. Python 3.14 does not work with the `tiktoken` version required by this CrewAI release.

From the repository root, create and activate the Python 3.12 environment:

```bash
.venv/bin/uv venv --python 3.12 --seed .venv312
source .venv312/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install "crewai==1.15.54" "fastmcp==3.4.17" "mcp==1.30.0"
```

If `.venv/bin/uv` is not available, install `uv` into the existing environment first:

```bash
.venv/bin/python -m pip install uv
```

Make sure Ollama is running and the model in `.env` is available:

```bash
ollama pull qwen3:1.7b
```

Run the sequential crew:

```bash
python Day17-crewai/main.py
```

Run the memory demo:

```bash
python Day17-crewai/main.py memory
```

The memory demo also needs the embedding model:

```bash
ollama pull nomic-embed-text
```

## How it works

```mermaid
flowchart TD
    S["START"] --> C["System Checker"]
    C -->|"RAM and disk values"| D["Python Developer"]
    D -->|"Python script"| R["Code Reviewer"]
    R --> E["END"]
    C -->|"MCP tool calls"| M["FastMCP server"]
    M -->|"memory_usage / disk_usage"| C
```

1. **Check:** the system checker calls `memory_usage()` and `disk_usage()` through the FastMCP server.
2. **Write:** the Python developer receives the real values in task context and writes a standard-library monitoring script under 25 lines.
3. **Review:** the reviewer receives the generated script and checks for real problems.
4. **Finish:** CrewAI runs the tasks sequentially and `main.py` prints each task's output.

The MCP client starts `server.py` for each tool call, so run `main.py` rather than starting the MCP server separately.

## Output

![CrewAI sequential demo](./screenshots/crewai-demo.png)

- The checker called `disk_usage()` and `memory_usage()` through MCP.
- The output reported total RAM, available RAM, and disk total, used and free values.
- The developer then received the real values and started writing the monitoring script.
- The crew ran in sequence: system checker, Python developer, then code reviewer.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Crew | The agents and tasks managed by CrewAI |
| Agent | A role, goal, backstory, model and optional tools |
| Task | A job assigned to an agent, with expected output and optional context |
| Sequential process | Tasks run in order, with later tasks receiving earlier task context |
| MCP tool | A function exposed by `server.py` and called by a CrewAI agent |
| `Memory` | The CrewAI memory object used by the standalone memory demo |

## Limitations

- The agents use the same local model, so one model can make the same mistake in checking, coding and review.
- The reviewer is a model review, not a test run. Generated code should be executed before use.
- `server.py` reads Linux `/proc/meminfo` and uses Linux disk values, so it is Linux-specific.
- The sequential crew makes several model calls and can take time on CPU-only Ollama.
- The memory demo uses a separate Ollama embedding model and stores memory only for that run.
- The package pins in this README are the verified combination for the current project. Newer package releases may change APIs or dependency constraints.
