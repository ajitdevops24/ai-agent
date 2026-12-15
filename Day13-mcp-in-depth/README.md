# Day 13: MCP in Depth

## Goal

Connect one AI agent to several MCP servers at once, one over stdio and one over HTTP. The agent reads an MCP resource and runs a multi-step loop: the model plans one tool call at a time, and Python calls it through the Model Context Protocol (MCP).

## What I built

| File | Responsibility |
|------|----------------|
| `system_server.py` | Stdio MCP server that exposes the `memory_usage()`, `system_uptime()`, and `disk_usage()` tools |
| `ops_server.py` | HTTP MCP server that exposes the `check_port()` and `host_info()` tools and the `devops://runbook` resource |
| `agent.py` | Connects to both servers, builds a tool registry, reads resources, plans one tool call at a time, feeds results back, and writes the final answer |

## Tech used

Python, FastMCP, Ollama with an OpenAI-compatible API, `openai`, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run

Use two terminals. Make sure Ollama is running and the model in `.env` is available.

Terminal 1, start the HTTP server:

```bash
source .venv/bin/activate
cd Day13-mcp-in-depth
python3 ops_server.py
```

Terminal 2, run the agent:

```bash
source .venv/bin/activate
cd Day13-mcp-in-depth
cp ../.env.example .env  # only needed the first time
python3 agent.py
```

The agent starts `system_server.py` itself (stdio), but `ops_server.py` must already be running (HTTP). Type `quit` to exit.

Try:

- `Is port 8000 open on localhost?`
- `How much RAM is free and how long has the machine been up?`
- `Disk is filling up, what should I check?`

## How it works

```mermaid
flowchart TD
    S1["system_server.py (stdio)"] --> D["Agent connects and discovers tools"]
    S2["ops_server.py (HTTP)"] --> D
    D --> R["Tool registry: tool name maps to its client"]
    D --> X["Resources read as context"]
    U["User enters a request"] --> P["Planner prompt: request, context, tools, work done"]
    R --> P
    X --> P
    P --> L["Model returns a JSON plan"]
    L --> V{"Tool, FINISH, repeat or step limit?"}
    V -- "Tool" --> C["Registry finds the right client and calls the tool"]
    C --> O["Observation added to the work done"]
    O --> P
    V -- "Otherwise" --> A["Model writes the final answer"]
    A --> U
```

1. **Connect:** `AsyncExitStack` opens a `Client` for every entry in `SERVERS`. A file path starts a stdio server, and a URL connects to an HTTP server.
2. **Register:** `list_tools()` is called on each client, and every tool name is stored with the client that owns it.
3. **Read resources:** `list_resources()` and `read_resource()` load the `devops://runbook` text, which becomes extra context for the planner.
4. **Plan:** the planner prompt contains the request, the runbook, the tool descriptions, and the calls already done. The model returns JSON with one tool name and arguments, or `FINISH`.
5. **Act:** the registry finds the owning client and calls the tool. The result is added to the calls already done, and the loop plans again.
6. **Stop:** the loop ends on `FINISH`, an unreadable plan, a repeated call, or after 5 steps. Tool errors are added as observations so the planner can adapt.
7. **Answer:** the model writes the final answer from the collected results.

The MCP servers do the actual system work. The model only chooses which tool to call next; it does not read the machine's RAM or ports itself.

## Output

![MCP agent demo](./screenshots/mcp-demo.png)

- The agent connects to both servers and lists all five tools.
- A port question uses one tool from the HTTP server.
- A RAM and uptime question uses two tools in sequence from the stdio server, and the agent combines the results into one answer.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Transport | How the client reaches a server: stdio (the client starts it) or HTTP (it runs separately) |
| Tool registry | A dictionary that maps each tool name to its client and schema |
| Resource | Read-only data a server exposes, here `devops://runbook` |
| Plan-act loop | Repeated cycle of plan, call a tool, observe, until the request is answered |
| Observation | The result of a tool call, fed back to the planner |

## Limitations

- Tool names must be unique across servers; a duplicate name overwrites the earlier tool in the registry.
- `memory_usage()` and `system_uptime()` read Linux `/proc` files, so they are Linux-specific. In a container or VM, reported resources may reflect that environment rather than the physical host.
- A small model can still choose the wrong tool; the loop only protects against repeated calls, unreadable plans, and tool errors.
- Resources are read once at startup, so changes to a resource need an agent restart.
- Requests are independent; the agent does not keep conversation memory.