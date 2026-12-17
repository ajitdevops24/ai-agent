# Day 15: Production-Ready Agents

## Goal

Make the Day 14 agent team safe to run and easy to debug. The team now has limits on revisions, retries and time, input validation, logging to a file, and permissions that are enforced on every tool call. Only approved code is saved, and only the manager is allowed to save it.

## What I built

| File | Responsibility |
|------|----------------|
| `core.py` | Settings from `.env`, logging, `call_llm()` with a timeout and retries, `validate_task()`, and the permission-checked `run_tool()` |
| `agents.py` | The shared state and the three agents (`research()`, `write_code()`, `review()`), with objective checks in the reviewer |
| `team.py` | The manager rules (`next_worker()`), the revision loop, saving approved code, and the chat loop |
| `test_core.py` | Offline tests that need no model, plus a live model check |

## Tech used

Python, Ollama with an OpenAI-compatible API, `openai`, `python-dotenv`, `logging`, VS Code on WSL (Ubuntu)

## How to run

From the repository root:

```bash
source .venv/bin/activate
cd Day15-production-agents
cp ../.env.example .env  # only needed the first time
python3 test_core.py
python3 test_core.py live
python3 team.py
```

- `python3 test_core.py` runs four offline tests and needs no model.
- `python3 test_core.py live` makes one real call to check the model connection.
- `python3 team.py` runs the team. Make sure Ollama is running and the model in `.env` is available. Type `quit` to exit.

Settings in `.env`:

| Setting | Default | Meaning |
|---------|---------|---------|
| `MODEL`, `BASE_URL`, `API_KEY` | `qwen3:4b`, Ollama URL, `ollama` | Which model to call |
| `MAX_REVISIONS` | 3 | Most code versions the team may write |
| `MAX_RETRIES` | 3 | Attempts per model call |
| `TIMEOUT` | 180 | Seconds to wait for one model reply |

Try:

- `Write a Python function that checks whether a TCP port is open on a host`
- `Write a Python script that checks disk usage and warns above 80 percent`
- Just spaces, to see the validation message

After an approved run:

```bash
ls output/
tail -20 agent.log
```

## How it works

```mermaid
flowchart TD
    I["Task"] --> V["validate_task()"]
    V -- "empty or too long" --> X["Rejected with a message"]
    V --> M{"next_worker()"}
    M -- "no research" --> R["research()"]
    M -- "no code" --> C["write_code()"]
    M -- "no review" --> RV["review()"]
    R --> M
    C --> M
    RV --> M
    R -. "every model call" .-> L["call_llm(): timeout and retries"]
    C -.-> L
    RV -.-> L
    M -- "approved" --> S["run_tool(manager, save_code)"]
    M -- "3 versions, not approved" --> N["Nothing saved"]
    S --> O["output/name.py"]
```

1. **Validate:** `validate_task()` strips the task and rejects an empty one, a one made of spaces, or one over 5000 characters, before any model call.
2. **Call safely:** every agent calls `call_llm()`. It sets a timeout, retries a failed call with a growing wait (2 s, then 4 s), removes `<think>` blocks from the reply, and raises `RuntimeError` when the retries run out. The client's own retries are turned off, so only this loop retries.
3. **Manage:** `next_worker()` is plain Python. It picks research, coding or review, and finishes when the code is approved or `MAX_REVISIONS` versions have been written.
4. **Check:** the reviewer runs `ast.parse()` and `missing_attributes()` before the model review, as on Day 14. Neither check runs the code.
5. **Save with permission:** `run_tool()` looks up the agent in `PERMISSIONS`. Only the manager may use `save_code`. A denied call is logged as `DENIED` and raises `PermissionError`. The file name is built from the task with only `a-z`, `0-9` and `_`, so a task cannot choose a path.
6. **Log:** every step goes to the console and to `agent.log` with a timestamp and a level.
7. **Fail safely:** `main()` catches validation errors and model failures, prints a clear message, and keeps the chat running.

## Output

### A full run

![Team run](./screenshots/team-run.png)

- The task was `Write a Python function that checks whether a TCP port is open on a host`.
- The team followed `research -> coding -> review`, the reviewer approved the first version, and the manager saved it.
- The log shows `ALLOWED: manager uses save_code` just before the file was written.
- The model calls took about 42 seconds for research, 38 for coding and 29 for the review, about two minutes in total on a CPU.

### The saved file and the log

![Saved file and log](./screenshots/log-and-output.png)

- `output/` holds the approved script, `write_a_python_function_that_checks_whet.py`. The name is cut at 40 characters.
- `agent.log` records each manager decision, model attempt and review result.
- The older lines in this log with `needs_revision - bad` and `Not approved after 3 versions` come from the offline tests, which also write to `agent.log`.

## Debug it

Do these one at a time, then undo each change.

**Drill 1: Ollama stopped.** Stop Ollama and run a task. The log shows attempt 1, a 2 s wait, attempt 2, a 4 s wait and attempt 3. Then `Team stopped` appears with a message, and the chat keeps running. Start Ollama again.

**Drill 2: a tiny timeout.** Set `TIMEOUT=2` in `.env` and run a task. A CPU model cannot reply in 2 seconds, so the log shows timeouts and retries. Set it back to 180.

**Drill 3: a denied tool.** In `python3` run:

```python
from core import run_tool
run_tool("coding", "save_code", "t", "x = 1")
```

You get a `PermissionError`, and `agent.log` has a `DENIED` line. Then run it with `"manager"` and see it succeed.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Timeout | The longest wait for one model reply, so a stuck call cannot hang the agent |
| Retry | Trying a failed call again, with a longer wait each time |
| Validation | Checking input before using it |
| Permission | A rule saying which agent may use which tool |
| Logging | Writing a timestamped record of what the agent did |
| Guardrail | A limit that stops a loop or action, such as `MAX_REVISIONS` |

## Limitations

- Permissions control what the agents can do, not whether the code is correct. Approved code still needs to be read and run by a person. In the run above, `connect_ex()` returns 0 when the port is open, so the logic is right, but an unresolvable host name raises `socket.gaierror`, which the script does not handle, even though the review said it handles timeouts.
- All agents use the same small model, so they can share the same mistake. The checks in `review()` catch only syntax errors and standard-library names that do not exist.
- A reply from the model is retried only when the call fails. A call that succeeds with a poor answer is not retried.
- Log times use the machine's clock, which is UTC in this WSL setup, so they differ from local time.
- `test_core.py` writes to `agent.log` too, so test lines and real runs share one log.
- Saved file names are shortened to 40 characters and can end mid-word, and a second task with the same name overwrites the first file.
- Requests are independent; the team does not keep memory between tasks.