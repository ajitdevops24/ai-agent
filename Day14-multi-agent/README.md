# Day 14: Multi-Agent Systems

## Goal

Build a small team of specialist agents that work on one DevOps task. A research agent gathers facts, a coding agent writes a Python script, and a reviewer agent checks it. A manager decides who works next and sends the code back for revision until it is approved or the revision limit is reached.

## What I built

| File | Responsibility |
|------|----------------|
| `agents.py` | The shared state and the three agents: `research()`, `write_code()` and `review()`, plus two objective checks used by the reviewer |
| `team.py` | The manager rules (`next_worker()`), the revision loop (`run_team()`) and the chat loop |
| `parallel_demo.py` | Compares sequential and parallel execution of independent work with `asyncio.gather` |

## Tech used

Python, Ollama with an OpenAI-compatible API, `openai`, `python-dotenv`, `asyncio`, VS Code on WSL (Ubuntu)

## How to run

From the repository root:

```bash
source .venv/bin/activate
cd Day14-multi-agent
cp ../.env.example .env  # only needed the first time
python3 team.py
```

Make sure Ollama is running and the model in `.env` is available. Type `quit` to exit. Each task makes three or more model calls, so expect a minute or two on a CPU.

Try:

- `Write a Python script that checks disk usage and warns above 80 percent`
- `Write a Python function that checks whether a TCP port is open on a host`
- `Write a Python script that counts ERROR lines in a log file`

Run the parallel demo (no model needed):

```bash
python3 parallel_demo.py
```

## How it works

```mermaid
flowchart TD
    T["Task"] --> M{"next_worker()"}
    M -- "no research" --> R["research()"]
    M -- "no code" --> C["write_code()"]
    M -- "no review" --> V["review()"]
    R --> M
    C --> M
    V --> M
    M -- "approved or 3 versions written" --> F["Finish: print research, code, review"]
```

1. **Research:** the research agent writes short notes on the task for the coding agent.
2. **Code:** the coding agent writes a Python program from the task, the notes, and any reviewer feedback.
3. **Review:** two objective checks run first, and neither runs the code. `ast.parse()` catches syntax errors, and `missing_attributes()` catches standard-library names that do not exist, such as `os.disk_usage`. If both pass, the model reviews correctness and returns JSON with `approved` or `needs_revision` and feedback.
4. **Revise:** on `needs_revision`, the manager sends the feedback back to the coding agent. This repeats until the review is `approved` or 3 versions have been written.
5. **Finish:** the team prints the research, the final code, the last review, and the history of who worked.

The manager is plain Python because its decisions follow fixed rules. That saves a model call on every step, and the manager cannot return a malformed answer.

## Output

### The team

![Multi-agent demo](./screenshots/multi-agent-demo.png)

- The manager moves from research to coding to review and finishes after one pass.
- The history line `research -> coding -> review` shows which agents worked and in which order.
- **The approved code is not actually correct.** It unpacks four values from `shutil.disk_usage()`, which returns only three (`total, used, free`), so it would fail with a `ValueError`. The research notes invented a `percent` value, the coder copied it, and the reviewer approved it.
- The objective checks cannot catch this: `shutil.disk_usage` is a real function, and wrong unpacking needs the code to run. Only a stronger reviewer or a test would catch it.

### Parallel execution

![Parallel demo](./screenshots/parallel-demo.png)

- Three independent checks take 9.01 seconds one after another.
- The same checks take 4.00 seconds with `asyncio.gather`, which is the time of the slowest check.

## Key concepts

| Term | Meaning in this project |
|------|--------------------------|
| Specialist agent | One prompt with one job: research, code or review |
| Manager | The code that decides which agent acts next |
| Shared state | One dictionary holding the task, research, code, review and history |
| Revision loop | Code, review and feedback repeated until approved or limited |
| Objective check | A check done by code, not by the model, such as `ast.parse()` |
| Parallel execution | Independent work started together with `asyncio.gather` |

## Limitations

- All three agents use the same small model, so they can share the same mistake. In the run above, a wrong fact in the research notes passed through the coder and the reviewer unchanged.
- The objective checks never run the code. They catch syntax errors and non-existent standard-library names, but not wrong arguments, wrong return values, wrong unpacking or logic errors, which only a model review or a real test can catch.
- Approval from the model reviewer is an opinion, not proof. Always run and read generated code before using it.
- The agents run one after another because each needs the previous result. Parallel execution only helps independent work.
- `parallel_demo.py` uses `sleep` to simulate work. Real model calls to a single local Ollama may not speed up in parallel.
- Requests are independent; the team does not keep memory between tasks.