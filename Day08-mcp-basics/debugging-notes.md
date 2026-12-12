# Debugging Notes: Day 08 MCP Agent

These notes summarize the VS Code debugging practice for `Day08-mcp-basics`.

## Basic VS Code debugging

1. Open `agent.py` and start **Python Debugger: Python File** with **F5**.
2. Enter the query in the **Terminal** panel. Python's `input()` reads from the terminal, not the Debug Console.
3. Click the gutter beside a line number to add a breakpoint. A red dot marks it.
4. At a breakpoint, inspect variables in the Variables panel or hover over them.

Useful keys:

| Key | Action |
|---|---|
| F5 | Continue to the next breakpoint |
| F10 | Step over the current line |
| F11 | Step into a function |
| Shift+F11 | Step out of the current function |
| F9 | Toggle a breakpoint on the current line |
| Shift+F5 | Stop debugging |

You can add a breakpoint while debugging. If execution already passed that line, it will stop the next time it reaches it; restart if you need to revisit a line that will not run again.

## Scenario 1: Ask for uptime

**Query:** `How long has this machine been running?`

Set breakpoints:

- `agent.py`, line 143: before `choose_tool(user_input, tools)`.
- `agent.py`, line 150: before the MCP tool call.
- Optional: `server.py`, line 40: after uptime is read from `/proc/uptime`.

Walkthrough:

1. At line 143, inspect `user_input`.
2. Press F10 to run the planner call. It may take a moment while the model responds.
3. At line 150, inspect `tool_name` and `arguments`. Expected: `system_uptime` and `{}`.
4. Press F5. If the optional server breakpoint is enabled and hit, inspect `total_seconds`, then step through the hour/minute calculations.
5. Continue and compare the result printed by the agent.

## Scenario 2: Ask for host information

**Query:** `What are this machine's hostname and operating system?`

Use the same `agent.py` breakpoints. Expected at line 150: `tool_name` is `host_info` and `arguments` is `{}`.

Optional server breakpoint: `server.py`, line 52. Inspect `hostname`, then line 53 for `os_info`. Continue to see the formatted result.

## A startup error we encountered

The error was:

```text
ValueError: Could not infer a valid transport from: server.py
```

The selected workspace interpreter had FastMCP 4.2.0. In that environment, the plain string `"server.py"` was not being treated as a local script path. The agent now passes a `Path` for the sibling server script:

```python
Client(Path(__file__).resolve().with_name("server.py"))
```

`Path(__file__)` starts from the location of `agent.py`; `resolve()` makes it absolute; `with_name("server.py")` points to the neighboring server file. This also avoids relying on the terminal's current working directory.

The program connects to the MCP server and discovers tools before it displays the `You :` prompt. If the prompt does not appear, check the Terminal and Debug Console for a startup error.

## Breakpoints in `server.py`

The MCP client starts `server.py` as a separate process. A breakpoint in `agent.py` can work while one in `server.py` does not, unless subprocess debugging is enabled in the debugger configuration. If the server breakpoint is not hit, continue with the agent breakpoints and inspect `tool_name`, `arguments`, and the returned `result`.
