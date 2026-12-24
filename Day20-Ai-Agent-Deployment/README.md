# Day 20: Deploying the Agent as an API in Docker

## Goal

Turn the LangChain agent into a service that other programs can call, and run it in a Docker container. The API has health and readiness checks, a rate limit, retries, a timeout and request logging, and talks to Ollama running on the host machine.

## What I built

| File | Responsibility |
|------|----------------|
| `main.py` | The FastAPI app: `/health`, `/ready`, `/chat`, rate limit, retry, timeout and logging |
| `agent.py` | The LangChain agent |
| `model.py` | The `ChatOllama` model, configured from environment variables |
| `schemas.py` | The request and response shapes for `/chat` |
| `requirements.txt` | Python packages for the image |
| `Dockerfile` | Builds the image |
| `docker-compose.yml` | Runs the container with its port, settings, host mapping and health check |
| `.dockerignore` | Keeps virtual environments and `.env` out of the image |
| `.env.example` | The settings to copy into `.env` |

## Tech used

Python, FastAPI, Uvicorn, LangChain, `langchain-ollama`, `tenacity`, `httpx`, Docker Engine and Docker Compose, Ollama (`qwen3:1.7b`), VS Code on WSL (Ubuntu)

## How to run

Requirements: Docker Engine with the Compose plugin running in WSL (systemd enabled), and Ollama with the model pulled.

**1. Let containers reach Ollama.** By default Ollama listens only on localhost. Make it listen on all addresses:

```bash
sudo mkdir -p /etc/systemd/system/ollama.service.d
sudo tee /etc/systemd/system/ollama.service.d/override.conf <<'EOT'
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
EOT
sudo systemctl daemon-reload && sudo systemctl restart ollama
ss -ltn | grep 11434     # should show 0.0.0.0 or *
```

**2. Create `.env`** from the example and **start the container**:

```bash
cd Day20-Ai-Agent-Deployment
cp .env.example .env
docker compose up --build
```

**3. Test it** from a second terminal:

```bash
curl localhost:8000/health
curl localhost:8000/ready
curl -s --max-time 300 localhost:8000/chat -H 'content-type: application/json' \
     -d '{"message":"What is Docker?"}'
docker compose ps        # api shows (healthy)
```

The first `/chat` call can take a minute while Ollama loads the model. Interactive docs are at `http://localhost:8000/docs`. Stop with `Ctrl+C`, then `docker compose down`.

Settings in `.env`:

| Variable | Default | Meaning |
|----------|---------|---------|
| `MODEL_NAME` | `qwen3:1.7b` | The Ollama model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Where Ollama is; in Docker use `http://host.docker.internal:11434` |
| `REQUEST_TIMEOUT` | `120` | Seconds before `/chat` gives up with 504 |
| `RATE_LIMIT` | `10` | Requests per minute per client |

## How it works

```mermaid
flowchart TD
    C["Client: curl or /docs"] --> F["POST /chat in the FastAPI container"]
    F --> R{"Under the rate limit?"}
    R -- "no" --> X429["429 Rate limit exceeded"]
    R -- "yes" --> T["Run the agent with retry and timeout"]
    T --> M["ChatOllama, then Ollama on the host at host.docker.internal:11434"]
    M --> T
    T -- "timeout" --> X504["504 Agent request timed out"]
    T -- "error after retry" --> X500["500 Agent execution failed"]
    T -- "answer" --> OK["200 with the answer"]
```

1. **Health and readiness:** `/health` says the process is up and never depends on Ollama. `/ready` checks that Ollama answers, so a deployment can tell "running" from "able to work".
2. **Rate limit:** each client may send `RATE_LIMIT` requests per minute, counted in memory. Extra requests get 429 without touching the model.
3. **Retry:** if the agent call fails, it is tried once more after a short wait.
4. **Timeout:** the whole call, retry included, must finish within `REQUEST_TIMEOUT` seconds, or the client gets 504.
5. **Logging:** every `/chat` call logs a request ID, then `request_completed` with its duration, or the failure. `docker compose logs api` shows them.
6. **Container to host:** inside a container, `localhost` is the container itself. `extra_hosts: host.docker.internal:host-gateway` gives the container a name for the host, so the model can reach Ollama there. Docker Desktop adds that name by itself; Docker Engine needs this line.
7. **Health check:** Compose calls `/health` every 10 seconds and marks the container `healthy` or `unhealthy`.

## Output

![Swagger UI: POST /chat returning 200](./screenshots/fastapi-chat.png)

![Swagger UI: GET /health returning ok](./screenshots/fastapi-health.png)

- `/health` returns `{"status": "ok"}`.
- `POST /chat` with `what is k8s` returns 200 and an answer from the model running in Ollama on the host.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Image and container | The image is the packaged app; the container is one running copy of it |
| Dockerfile | The recipe that builds the image: base, packages, code, start command |
| Docker Compose | Describes how to run the container (port, settings, health check) in one file |
| `host.docker.internal` | The container's name for the host machine, where Ollama runs |
| Health vs readiness | Alive, versus able to do its work (Ollama reachable) |
| Rate limit | Caps how often one client can call the agent |
| Retry and timeout | Retry covers brief failures; the timeout stops a request from hanging |
| `.dockerignore` | Keeps `.venv`, caches and `.env` out of the image |
| `env_file` | Passes the settings in `.env` into the container at start |

## Troubleshooting

| Symptom | Cause and fix |
|---------|---------------|
| `/ready` says `not_ready` | Ollama is not reachable from the container. Check `ss -ltn \| grep 11434` shows `0.0.0.0` or `*`, and that `extra_hosts` is in `docker-compose.yml`. |
| `/chat` returns 500 | Run `docker compose logs api`. A `ConnectError` means Ollama is unreachable; a "model not found" error means `ollama pull` the model. |
| `/chat` returns 504 | The model took longer than `REQUEST_TIMEOUT`, usually the first call after loading. Raise the value in `.env`. |
| Invalid port or URL error in the logs | The last line of `.env` had no newline, so an appended setting joined the URL. Check with `cat -A .env`. |
| `permission denied ... docker.sock` | Add your user to the `docker` group and open a new terminal. |

## Limitations

- The rate limit lives in the process's memory, is counted per client address, and resets on restart. Behind Docker's port mapping, many clients can appear as one address, and several replicas would not share the count.
- The agent has no tools yet and no conversation memory. Each request is independent.
- Making Ollama listen on `0.0.0.0` exposes it to the network the container uses. This is fine on a local machine, but not on a shared one without a firewall.
- A CPU-only model is slow, especially on the first call after it loads.
- There is no authentication on the API.
- The container runs as root and `requirements.txt` does not pin versions, so a rebuild can pull newer packages.
- The retry repeats a failed call once, which adds waiting time when Ollama is down.
