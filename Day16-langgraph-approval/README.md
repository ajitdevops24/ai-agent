# Day 16: LangGraph with Human Approval

## Goal

Rebuild the tool-using agent as a LangGraph graph that pauses for a human decision. Before every tool call the graph stops, shows the tool and its arguments, and waits for a yes or no. The tool runs only after approval, and a rejection is recorded so the final answer can say the call was not run.

## What I built

| File | Responsibility |
|------|----------------|
| `server.py` | MCP server that exposes the `memory_usage()`, `disk_usage()`, and `check_port()` tools |
| `graph.py` | The LangGraph graph: the state, the planner, approval, tool and answer nodes, and the saved checkpoints |
| `main.py` | Starts the MCP server, runs each request through the graph, and asks you to approve or reject each tool call |

## Tech used

Python, LangGraph, FastMCP, Ollama with an OpenAI-compatible API, `openai`, `python-dotenv`, VS Code on WSL (Ubuntu)

## How to run

From the repository root:

```bash
source .venv/bin/activate
pip install langgraph
cd Day16-langgraph-approval
cp ../.env.example .env  # only needed the first time
python3 main.py
```

Make sure Ollama is running and the model in `.env` is available. The MCP client starts `server.py` when the agent connects, so run `main.py` rather than starting the server separately. Type `quit` to exit.

Try:

- `How much RAM is free?`
- `How much disk space is free, and is port 8000 open on localhost?`

Answer `yes` or `y` to approve a tool call. Answer anything else, such as `no`, to reject it.

## How it works

```mermaid
flowchart TD
    S["START"] --> P["planner: model picks one tool, or FINISH"]
    P -- "tool chosen" --> A["approval: interrupt() pauses the graph"]
    P -- "FINISH, no plan, rejected tool, or 5 steps" --> R["answer: model writes the reply"]
    A -- "you answer yes" --> T["tool: MCP server runs it"]
    A -- "you answer no" --> P
    T --> P
    R --> E["END"]
```

1. **Plan:** `planner_node` sends the request, the tool list and the calls so far to the model. The model returns JSON with a tool name and arguments, or `FINISH`.
2. **Pause:** `approval_node` calls `interrupt()`. The graph stops and returns control to `main.py`, with the tool and arguments for you to read.
3. **Decide:** `main.py` asks `Approve? (yes/no)` and resumes the graph with `Command(resume=...)`. `yes` or `y` approves the call. Any other answer rejects it.
4. **Act or skip:** on approval, `tool_node` calls the MCP tool and records the result. On rejection, the graph records `rejected by the user, not run` and returns to the planner.
5. **Repeat:** the planner sees the results so far and picks the next tool. If it proposes a tool you already rejected, the graph goes straight to the answer and does not ask again.
6. **Stop:** the graph ends when the model returns `FINISH`, the plan cannot be read, or 5 steps have been used.
7. **Answer:** `answer_node` writes the reply from the recorded results. For a rejected call it says the call was not run and that the result is unknown.

The graph can pause and continue only because `InMemorySaver` saves its state after each step. Each request gets its own `thread_id`, so one request never inherits another's saved state.

## Output

![LangGraph approval demo](./screenshots/langgraph-approval-demo.png)

- The agent discovers the three tools from the MCP server.
- `How much RAM is free?` pauses at `APPROVAL NEEDED: memory_usage {}`. After `y`, the tool runs and the answer reports the available RAM.
- In the second question, `disk_usage` is approved with `yes` and runs.
- The planner then proposes `check_port` for port 8000. Rejecting it with `no` skips the tool and goes straight to the answer.
- The answer gives the disk space and says the port check was not performed because it was rejected.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Graph | The agent's steps as nodes connected by edges, instead of a `while` loop |
| State | The data every node reads and updates: the request, the chosen action, the step count, the results and the answer |
| Node | One step of the graph: `planner_node`, `approval_node`, `tool_node` or `answer_node` |
| Reducer | `Annotated[list, operator.add]` makes each node's returned list add to the results instead of replacing them |
| `Command(goto=...)` | A node's way of choosing the next node |
| Checkpointer | `InMemorySaver`, which saves the state so a paused graph can continue |
| `thread_id` | The key one run's saved state is stored under; each request uses a new one |
| `interrupt()` and resume | `interrupt()` pauses the graph for a human, and `Command(resume=...)` continues it with their answer |

## Limitations

- `InMemorySaver` keeps state only while the program runs. A paused request cannot be resumed after a restart.
- Every tool call needs approval, including safe read-only ones. A real system might approve safe tools automatically.
- A rejection applies to the whole tool, not to one set of arguments. You cannot refuse `check_port` for one host and allow it for another in the same request.
- Approval controls which tools run, not whether the model reports results correctly. In an earlier run the model answered that port 8000 was "not open" when the check had not run. The answer prompt now says never to guess the result of a call that was not run, but a small model can still get this wrong.
- A tool name the model invents still reaches the approval prompt. If you approve it, the MCP error goes back to the planner.
- The agent stops after 5 steps, so a request that needs more tool calls is answered with what was gathered so far.
- `memory_usage()` reads the Linux `/proc` files, so it is Linux-specific.
- Requests are independent; the agent does not keep conversation memory.