# Day 21: DevOps Assistant Web Page (Capstone)

## Goal

Put a web page on top of the Day 20 container. You type a DevOps question in the browser, and the assistant answers it either with a live system check through MCP (RAM, disk, ports) or from the Docker, Kubernetes and Linux runbooks through RAG. The page shows every tool call while it happens, and an evaluation script measures whether the agent picks the right tool.

## What I built

| File | Responsibility |
|------|----------------|
| `agent.py` | The agent: MCP tools plus the `search_runbook` tool, built on first use, with the progress events for the page |
| `main.py` | The FastAPI app: the page at `/`, the live answer stream at `/ask`, `/health`, `/ready`, rate limit, timeout and logging |
| `server.py` | MCP server that exposes `memory_usage()`, `disk_usage()` and `check_port()` |
| `evaluate.py` | Asks 6 questions and checks that the right tool was used (or none) |
| `knowledge/` | The Docker, Kubernetes and Linux runbooks (from Day 12) |
| `frontend/` | `index.html`, `app.js` and `style.css` for the page |
| `requirements.txt`, `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.env.example` | Packaging and settings, as in Day 20 |

## Tech used

Python, FastAPI, Server-Sent Events, LangChain 1.x (`create_agent`), `langchain-mcp-adapters`, the official `mcp` SDK, `InMemoryVectorStore`, Ollama (`qwen3:4b`, `nomic-embed-text`), HTML, CSS and JavaScript, Docker Engine and Docker Compose, VS Code on WSL (Ubuntu)

## How to run

Requirements, all from Day 20: Docker Engine with Compose in WSL, and Ollama listening on all addresses (`OLLAMA_HOST=0.0.0.0`, check with `ss -ltn | grep 11434`). Pull the models once:

```bash
ollama pull qwen3:4b
ollama pull nomic-embed-text
```

Use `qwen3:4b`. In Day 19 the 1.7b model was too small to pick tools reliably.

Then, from the repository root (stop the Day 20 container first, because both use port 8000):

```bash
cd Day21-devops-assistant
cp .env.example .env
docker compose up --build
```

Open **http://localhost:8000** and try:

- `How much disk space is free?`
- `How is memory on this machine?`
- `Is port 11434 open on host.docker.internal?`
- `My pod is in CrashLoopBackOff, what should I check?`
- `How do I free up Docker disk space?`

The first question is slow because the model loads and the runbooks are embedded. Run the evaluation from a second terminal (about 10 model calls, so it takes several minutes on a CPU):

```bash
docker compose exec api python evaluate.py
```

Stop with `Ctrl+C`, then `docker compose down`.

Settings in `.env`:

| Variable | Default | Meaning |
|----------|---------|---------|
| `MODEL_NAME` | `qwen3:4b` | The Ollama chat model |
| `EMBED_MODEL` | `nomic-embed-text` | The Ollama embedding model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Where Ollama is; in Docker use `http://host.docker.internal:11434` |
| `REQUEST_TIMEOUT` | `180` | Seconds before a question gives up; raise it on a slow CPU |
| `RATE_LIMIT` | `10` | Questions per minute per client |

## How it works

```mermaid
flowchart TD
    B["Browser: question"] -->|"GET /ask"| API["FastAPI: check length, rate limit, timeout"]
    API --> AG["Agent: qwen3:4b via Ollama on the host"]
    AG --> D{"Model chooses"}
    D -- "live check" --> MCP["MCP server over stdio: memory_usage, disk_usage, check_port"]
    D -- "how-to" --> RAG["search_runbook: topic + question, top 3 chunks of that runbook"]
    D -- "no tool needed" --> ANS["Answer"]
    MCP --> AG
    RAG --> AG
    AG --> ANS
    AG -. "tool and tool_complete events" .-> B
    ANS -->|"complete event"| B
```

1. **Ask:** the page sends the question to `/ask`. The server rejects an empty or over-long question (400) and a client over the rate limit (429).
2. **Build once:** on the first question, `agent.py` reads the runbooks, splits them into 600-character chunks, embeds them into an in-memory store, starts the MCP server as a child process and builds the agent with four tools. Later questions reuse it. Building lazily lets the page start even while Ollama is still down.
3. **Choose:** the model decides which tool fits. Memory, disk and port questions go to MCP. How-to questions go to `search_runbook`, which needs a `topic` (docker, kubernetes or linux) and searches only that runbook.
4. **Stream:** the agent runs with `stream_mode="updates"`, so each step becomes an event as soon as it happens: `tool` when the model calls a tool, `tool_complete` with the start of its result, then `complete` with the final answer.
5. **Show:** the browser reads the stream and draws the activity feed, then the answer. A `Timed out` or failure also arrives as an event, so the page never hangs silently.
6. **Operate:** each question logs a request ID, its duration and the tools it used. `/health` says the process is up, and `/ready` checks that Ollama answers.
7. **Evaluate:** `evaluate.py` asks 6 questions, five that need a tool and one that must use none, and prints PASS or FAIL for each. It exits with code 1 if any case fails, so it can run in a pipeline.

## Output

![Page showing the tool trace while the assistant works](./screenshots/chat-trace.png)

![Page showing the CrashLoopBackOff answer](./screenshots/chat-answer.png)

![Evaluation run in the terminal](./screenshots/evaluation.png)

- For `My pod is in CrashLoopBackOff, what should I check?`, the activity feed shows `Using tool: search_runbook {"topic": "kubernetes", ...}`, then the runbook text the tool returned.
- The answer is built from that text: check the previous container's logs with `kubectl logs <pod-name> --previous`, and look for missing environment variables, wrong commands or database connection problems.
- In the evaluation, the memory, disk and port questions each used the right tool (`memory_usage`, `disk_usage`, `check_port`).
- On a CPU-only machine each tool question took one to two minutes with `qwen3:4b` (about 133 s, 124 s and 49 s for the first three).

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Server-Sent Events | The server keeps one HTTP response open and sends `data:` lines, so the page can show progress live |
| `stream_mode="updates"` | Makes the agent report each step as it finishes, instead of only the final answer |
| MCP over stdio | The agent starts `server.py` as a child process and calls its tools |
| RAG | The runbooks are cut into chunks, embedded, and the closest chunks are given to the model |
| `Literal` topic | Limits `search_runbook` to the three runbooks, so the search stays inside one topic |
| Lazy agent build | The agent is created on the first question, not at start-up |
| Tool trace | The list of tool calls shown on the page, so an answer can be checked |
| Evaluation | A fixed set of questions with an expected tool, run to measure the agent instead of trusting a few chats |
| Health vs readiness | Alive, versus able to work (Ollama reachable) |

## Troubleshooting

| Symptom | Cause and fix |
|---------|---------------|
| `Timed out` in the page | The model took longer than `REQUEST_TIMEOUT`. Set a larger value in `.env`, for example `300`, then `docker compose up -d --force-recreate`. |
| `The assistant failed` | Run `docker compose logs api`. Usually Ollama is unreachable (see Day 20) or a model is not pulled. |
| `Too many questions` | You hit `RATE_LIMIT`. Wait a minute or raise it. |
| `/ready` says `not_ready` | Ollama is not reachable from the container. Check `ss -ltn \| grep 11434` and the `extra_hosts` line. |
| Port 8000 already in use | The Day 20 container is still running. Run `docker compose down` in that folder. |

## Limitations

- On a CPU a tool question takes one to two minutes with `qwen3:4b`, so `REQUEST_TIMEOUT` may need raising. A faster model is weaker at choosing tools.
- A small model can still pick the wrong tool or topic. The evaluation measures this; it does not prevent it.
- The assistant also answers off-topic questions from the model's own knowledge, with no tool and no runbook. The page's "Grounded" label is true only for questions it uses a tool for.

![Off-topic question answered without any tool](./screenshots/chat-offtopic.png)

- The tools run inside the container. `disk_usage` shows the container's disk, `memory_usage` shows the memory of the WSL machine, and a port check on `localhost` checks the container itself. Use `host.docker.internal` for services on the host.
- The runbook topics are fixed to docker, kubernetes and linux, and the file name must contain the topic. A new runbook needs a new topic added in `agent.py`.
- The runbooks are used as written. A risky command in a runbook becomes advice from the assistant.
- The MCP adapter starts a new server process for every tool call.
- The runbook index is rebuilt in memory after every restart.
- The rate limit is kept in memory per client address, and there is no login on the page. Ollama listens on all addresses, which is fine on a local machine but not on a shared network.
- Each question is independent; there is no conversation memory.
